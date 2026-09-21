from __future__ import annotations

import ctypes
from datetime import datetime
import json
import logging
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable
from uuid import uuid4

from PIL import Image

from camera.base import CameraController, CameraError, TransientCameraError
from photo.validation import validate_jpeg


CONNECTION_HELP = (
    "digiCamControl을 실행하고\n"
    "EOS 80D가 정상적으로 인식되었는지 확인한 뒤\n"
    "'카메라 다시 확인'을 눌러 주세요. EOS Utility 등 다른 카메라 "
    "프로그램은 종료해 주세요."
)


class DigiCamControlCommandError(TransientCameraError):
    """A DCC failure with an explicit/ambiguous completion distinction."""

    def __init__(self, message: str, *, ambiguous: bool = False) -> None:
        super().__init__(message)
        self.ambiguous = ambiguous


def camera_control_process_identity() -> tuple[int, ...] | None:
    """Return CameraControl.exe PIDs without starting another shell process."""
    if os.name != "nt":
        return None
    try:
        from ctypes import wintypes

        class ProcessEntry32W(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", wintypes.WCHAR * 260),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.Process32FirstW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessEntry32W),
        ]
        kernel32.Process32FirstW.restype = wintypes.BOOL
        kernel32.Process32NextW.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessEntry32W),
        ]
        kernel32.Process32NextW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)
        if snapshot in (0, ctypes.c_void_p(-1).value):
            return None
        entry = ProcessEntry32W()
        entry.dwSize = ctypes.sizeof(entry)
        process_ids: list[int] = []
        try:
            has_entry = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
            while has_entry:
                if entry.szExeFile.lower() == "cameracontrol.exe":
                    process_ids.append(int(entry.th32ProcessID))
                has_entry = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snapshot)
        return tuple(sorted(process_ids))
    except Exception:
        return None


class DigiCamControlCameraController(CameraController):
    """Camera adapter for an operator-started digiCamControl GUI.

    Exact, per-attempt paths identify captures. DCC's lastcaptured value is used
    only as a busy hint during recovery, never as the downloaded photo path.
    """

    def __init__(
        self,
        executable: Path,
        command_timeout: float = 20,
        capture_timeout: float = 20,
        file_timeout: float = 30,
        autofocus: bool = True,
        serial: str = "",
        recovery_timeout: float = 20,
        preflight_timeout: float = 20,
        preflight_directory: Path | None = None,
        process_identity_provider: Callable[[], tuple[int, ...] | None] | None = None,
        transfer_mode: str = "pc_and_camera",
    ) -> None:
        if transfer_mode not in {"pc_only", "pc_and_camera"}:
            raise ValueError("지원하지 않는 카메라 저장 방식입니다.")
        self.executable = executable
        self.command_timeout = command_timeout
        self.capture_timeout = capture_timeout
        self.file_timeout = file_timeout
        self.autofocus = autofocus
        self.serial = serial
        self.recovery_timeout = recovery_timeout
        self.preflight_timeout = preflight_timeout
        self.transfer_mode = transfer_mode
        self.preflight_directory = (
            preflight_directory.resolve() if preflight_directory is not None else None
        )
        self.connected_serial = ""
        self.model_name = ""
        self._connected = False
        self._prepared = False
        self._ready = False
        self._restart_required = False
        self._failure_process_identity: tuple[int, ...] | None = None
        self._dcc_process_identity: tuple[int, ...] | None = None
        self._allow_stale_busy_once = False
        self._cancel_requested = threading.Event()
        self._command_lock = threading.RLock()
        self._process_identity_provider = (
            process_identity_provider or camera_control_process_identity
        )
        self._logger = logging.getLogger("dsm_photo_booth")

    @staticmethod
    def _command_name(command: str) -> str:
        parts = command.split(" ", 2)
        return " ".join(parts[:2]) if parts else "unknown"

    @staticmethod
    def _parse_response(output: str) -> tuple[str, str]:
        marker = ":;response:"
        if marker not in output:
            raise ValueError("response marker missing")
        tail = output.rsplit(marker, 1)[1].strip()
        parts = tail.split(";")
        payload = parts[0].strip()
        message = ""
        for part in parts[1:]:
            if part.startswith("message:"):
                message = part.split(":", 1)[1].strip()
                break
        return payload, message

    def _command(
        self,
        command: str,
        timeout: float | None = None,
        *,
        ambiguous_on_failure: bool = False,
        diagnostic_timing: dict[str, float] | None = None,
    ):
        # ';' is DCC's pipe separator and must not enter a user-controlled path.
        if any(char in command for char in (';', '\n', '\r', '"')):
            raise CameraError(
                "digiCamControl 경로/설정에는 세미콜론·줄바꿈·따옴표를 사용할 수 없습니다."
            )
        if not self.executable.is_file():
            self._connected = False
            raise CameraError(
                "CameraControlRemoteCmd.exe를 찾을 수 없습니다. "
                "config의 digicamcontrol_path를 확인해 주세요."
            )

        command_started = time.monotonic()
        with self._command_lock:
            if diagnostic_timing is not None:
                diagnostic_timing["subprocess_started"] = time.monotonic()
            try:
                result = subprocess.run(
                    [str(self.executable), "/c", command],
                    cwd=str(self.executable.parent),
                    shell=False,
                    capture_output=True,
                    text=True,
                    errors="replace",
                    timeout=timeout or self.command_timeout,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except subprocess.TimeoutExpired as exc:
                self._connected = False
                raise DigiCamControlCommandError(
                    "digiCamControl 응답 시간이 초과되었습니다. " + CONNECTION_HELP,
                    ambiguous=True,
                ) from exc
            except OSError as exc:
                self._connected = False
                raise DigiCamControlCommandError(
                    "digiCamControl을 호출할 수 없습니다. " + CONNECTION_HELP,
                    ambiguous=ambiguous_on_failure,
                ) from exc
            finally:
                if diagnostic_timing is not None:
                    diagnostic_timing["subprocess_returned"] = time.monotonic()
                self._logger.info(
                    "카메라 명령 시간: command=%s, elapsed=%.3fs",
                    self._command_name(command),
                    time.monotonic() - command_started,
                )

        output = result.stdout or ""
        if result.returncode != 0:
            self._connected = False
            self._logger.error(
                "digiCamControl command exit failure: command=%s, exit=%s, stderr=%s",
                self._command_name(command),
                result.returncode,
                result.stderr,
            )
            raise DigiCamControlCommandError(
                "digiCamControl과 통신하지 못했습니다. " + CONNECTION_HELP,
                ambiguous=ambiguous_on_failure,
            )
        try:
            payload, message = self._parse_response(output)
        except ValueError as exc:
            self._connected = False
            self._logger.error(
                "digiCamControl malformed response: command=%s, stdout=%s, stderr=%s",
                self._command_name(command),
                output,
                result.stderr,
            )
            raise DigiCamControlCommandError(
                "digiCamControl 응답 형식을 확인할 수 없습니다. 로그를 확인해 주세요.",
                ambiguous=ambiguous_on_failure,
            ) from exc
        if payload.lower() == "error":
            self._connected = False
            self._logger.error(
                "digiCamControl explicit error: command=%s, message=%s",
                self._command_name(command),
                message or "unknown",
            )
            raise DigiCamControlCommandError(
                "카메라 명령을 처리하지 못했습니다. " + CONNECTION_HELP,
                ambiguous=False,
            )
        try:
            return json.loads(payload)
        except (ValueError, TypeError) as exc:
            self._connected = False
            raise DigiCamControlCommandError(
                "digiCamControl 응답 형식을 확인할 수 없습니다. 로그를 확인해 주세요.",
                ambiguous=ambiguous_on_failure,
            ) from exc

    @staticmethod
    def _identity_changed(
        previous: tuple[int, ...] | None,
        current: tuple[int, ...] | None,
    ) -> bool:
        return previous is not None and current is not None and previous != current

    def connect(self) -> None:
        started = time.monotonic()
        self._connected = False
        self._ready = False
        current_identity = self._process_identity_provider()
        cameras = self._command("list cameras")
        if not isinstance(cameras, list) or not cameras:
            raise TransientCameraError("연결된 카메라가 없습니다. " + CONNECTION_HELP)
        cameras = [str(value) for value in cameras]
        if self.serial:
            if self.serial not in cameras or not self.serial.isdigit():
                raise TransientCameraError(
                    "지정한 카메라 시리얼을 찾을 수 없습니다. "
                    "digicamcontrol_serial을 확인해 주세요."
                )
            self._command(f"set camera {self.serial}")
            selected = str(self._command("get camera"))
        else:
            eos_serials = [value for value in cameras if value.isdigit()]
            if not eos_serials:
                raise TransientCameraError(
                    "연결된 Canon EOS 카메라가 없습니다. " + CONNECTION_HELP
                )
            if len(eos_serials) != 1:
                raise CameraError(
                    "여러 카메라가 연결되어 있습니다. Canon EOS는 한 대만 연결하거나 "
                    "digicamcontrol_serial을 지정해 주세요."
                )
            eos_serial = eos_serials[0]
            selected = str(self._command("get camera"))
            if selected != eos_serial:
                self._command(f"set camera {eos_serial}")
                selected = str(self._command("get camera"))
            if selected != eos_serial:
                raise TransientCameraError(
                    "digiCamControl에서 Canon EOS 카메라를 선택해 주세요."
                )
        if selected not in cameras or (self.serial and selected != self.serial):
            raise TransientCameraError(
                "digiCamControl에서 사용할 카메라를 선택해 주세요."
            )
        if (self._dcc_process_identity is not None
                and self._identity_changed(self._dcc_process_identity, current_identity)):
            self._prepared = False
        if self.connected_serial and self.connected_serial != selected:
            self._prepared = False
        self.connected_serial = selected
        self.model_name = str(self._command("get property.devicename") or "")
        if not self.model_name:
            raise TransientCameraError(
                "digiCamControl이 카메라 모델을 준비하는 중입니다. 잠시 기다려 주세요."
            )
        self._dcc_process_identity = current_identity
        if self._restart_required and self._identity_changed(
            self._failure_process_identity, current_identity
        ):
            self._logger.info(
                "digiCamControl 재시작 감지: old=%s, new=%s",
                self._failure_process_identity,
                current_identity,
            )
            self._restart_required = False
            self._allow_stale_busy_once = True
        self._connected = True
        self._logger.info(
            "카메라 연결 확인: serial=%s, name=%s, process=%s, elapsed=%.3fs",
            selected,
            self.model_name,
            current_identity,
            time.monotonic() - started,
        )

    def _wait_until_remote_idle(self) -> None:
        deadline = time.monotonic() + self.preflight_timeout
        while True:
            last_captured = self._command("get lastcaptured")
            if last_captured != "-":
                self._allow_stale_busy_once = False
                return
            if self._allow_stale_busy_once:
                self._logger.warning(
                    "명시적 오류/재시작 후 남은 lastcaptured '-' 값을 한 번 무시합니다."
                )
                self._allow_stale_busy_once = False
                return
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CameraError(
                    "digiCamControl에서 촬영/전송 중 상태가 해제되지 않았습니다. "
                    "잠시 기다린 뒤 '카메라 다시 확인'을 눌러 주세요."
                )
            time.sleep(min(0.25, remaining))

    def _initialize_download_pipeline(self) -> None:
        if self.preflight_directory is None:
            return
        try:
            self.preflight_directory.mkdir(parents=True, exist_ok=True)
            probe = self.preflight_directory / ".write_check"
            probe.write_bytes(b"ready")
            probe.unlink()
        except OSError as exc:
            raise CameraError(
                "카메라 준비 폴더를 사용할 수 없습니다. data 폴더 권한과 저장 공간을 확인해 주세요."
            ) from exc
        self._command(f"set session.folder {self.preflight_directory}")
        self._command("set session.filenametemplate dsm_preflight")
        # Touch DCC's session/download subsystem without firing the shutter.
        self._command("list session")

    def preflight(self) -> None:
        started = time.monotonic()
        self._ready = False
        self._prepared = False
        self._cancel_requested.clear()

        connection_started = time.monotonic()
        self.connect()
        connection_elapsed = time.monotonic() - connection_started

        if self._restart_required:
            last_captured = self._command("get lastcaptured")
            if last_captured == "-":
                raise CameraError(
                    "이전 촬영 명령의 완료 여부가 불확실합니다. digiCamControl을 완전히 "
                    "재시작한 뒤 '카메라 다시 확인'을 눌러 주세요."
                )
            self._restart_required = False
            self._logger.info("이전 촬영 명령 종료를 확인해 촬영 상태를 복구했습니다.")

        idle_started = time.monotonic()
        self._wait_until_remote_idle()
        idle_elapsed = time.monotonic() - idle_started

        settings_started = time.monotonic()
        compression = str(self._command("get compressionsetting")).lower()
        if not compression or compression == "none" or "raw" in compression:
            raise CameraError(
                "카메라 화질을 JPEG 단독으로 설정해 주세요. "
                "RAW 또는 RAW+JPEG는 이번 연동에서 지원하지 않습니다."
            )
        transfer_values = {
            "pc_only": ("Save_to_PC_only", "Save to PC only"),
            "pc_and_camera": ("Save_to_PC_and_camera", "Save to PC and camera"),
        }
        remote_value, expected_value = transfer_values[self.transfer_mode]
        self._command(f"set transfer {remote_value}")
        actual_value = str(self._command("get transfer")).strip()
        if actual_value.casefold() != expected_value.casefold():
            raise TransientCameraError(
                f"카메라 저장 방식({self.transfer_mode}) 적용을 확인하지 못했습니다. "
                f"digiCamControl 전송 설정을 확인해 주세요. 현재: {actual_value}"
            )
        self._logger.info("카메라 저장 방식 확인: mode=%s, dcc=%s", self.transfer_mode, actual_value)
        self._command(
            "set session.useoriginalfilename false|session.lowercaseextension true|"
            "session.asksavepath false|session.downloadthumbonly false|"
            "session.deletefileaftertransfer false|session.allowoverwrite false"
        )
        self._initialize_download_pipeline()
        if str(self._command("get camera")) != self.connected_serial:
            raise TransientCameraError(
                "preflight 중 선택된 카메라가 변경되었습니다. 다시 확인해 주세요."
            )
        settings_elapsed = time.monotonic() - settings_started

        self._prepared = True
        self._ready = True
        self._logger.info(
            "카메라 preflight 준비 완료: connection=%.3fs, idle=%.3fs, "
            "settings=%.3fs, total=%.3fs, shutter=false",
            connection_elapsed,
            idle_elapsed,
            settings_elapsed,
            time.monotonic() - started,
        )

    def check_ready(self) -> None:
        """Use a lightweight, non-mutating home-screen readiness probe."""
        started = time.monotonic()
        self._ready = False
        self._prepared = False
        self._cancel_requested.clear()
        self.connect()

        if self._restart_required:
            last_captured = self._command("get lastcaptured")
            if last_captured == "-":
                raise CameraError(
                    "이전 촬영 명령의 완료 여부가 불확실합니다. digiCamControl을 완전히 "
                    "재시작하고 EOS 80D가 정상적으로 인식된 뒤 '카메라 다시 확인'을 "
                    "눌러 주세요."
                )
            self._restart_required = False

        self._wait_until_remote_idle()
        self._ready = True
        self._logger.info(
            "카메라 lightweight readiness 확인 완료: model=%s, total=%.3fs, "
            "settings=false, shutter=false",
            self.model_name,
            time.monotonic() - started,
        )

    def prepare_capture(self) -> None:
        # Run the same non-shutter checks immediately before a guest session.
        # This catches a cable/power change that happened after app startup.
        self.preflight()

    def focus_live_view_once(self) -> None:
        """Request one best-effort Live View AF without changing capture mode."""
        connected = self._connected
        try:
            # digiCamControl's documented Live View window command. Keep this
            # on the existing RemoteCmd lock, before the first countdown only.
            self._command("do LiveView_Focus")
        except CameraError:
            # AF is optional preview preparation. A rejected focus request must
            # not prevent the existing capture command from being attempted.
            self._connected = connected
            raise

    def capture(self, target_path: Path) -> Path:
        if (self._restart_required or not self._connected
                or not self._prepared or not self._ready):
            raise CameraError("카메라 재연결 및 촬영 준비가 필요합니다. " + CONNECTION_HELP)
        target_path = target_path.resolve()
        if target_path.exists():
            raise CameraError("이미 저장된 원본은 덮어쓸 수 없습니다.")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        attempt = target_path.parent / "camera_downloads" / uuid4().hex
        attempt.mkdir(parents=True, exist_ok=False)
        incoming = attempt / "capture.jpg"
        command = "capture" if self.autofocus else "capturenoaf"
        capture_started = time.monotonic()
        capture_requested_at = time.time()
        session_id = target_path.parent.name
        cut_id = target_path.stem.removeprefix("original_")
        attempt_id = attempt.name
        diagnostic_timing: dict[str, float] = {}
        remote_elapsed = 0.0
        file_elapsed = 0.0
        validation_elapsed = 0.0
        self._logger.info(
            "capture 요청 시작: requested_at=%s, command=%s, session=%s, "
            "cut=%s, attempt=%s",
            self._wall_timestamp(capture_requested_at),
            command,
            session_id,
            cut_id,
            attempt_id,
        )
        try:
            remote_started = time.monotonic()
            self._command(
                f"{command} {incoming}",
                self.capture_timeout,
                ambiguous_on_failure=True,
                diagnostic_timing=diagnostic_timing,
            )
            remote_completed = time.monotonic()
            remote_elapsed = remote_completed - remote_started
            if self._cancel_requested.is_set():
                raise InterruptedError("촬영이 취소되었습니다.")

            file_started = time.monotonic()
            file_first_detected, file_stable = self._wait_for_file(incoming)
            file_elapsed = file_stable - file_started

            validation_started = time.monotonic()
            staging = attempt / "verified.jpg"
            shutil.copyfile(incoming, staging)
            validate_jpeg(staging)
            jpeg_validated = time.monotonic()
            if target_path.exists():
                raise CameraError("이미 저장된 원본은 덮어쓸 수 없습니다.")
            staging.rename(target_path)
            original_committed = time.monotonic()
            validation_elapsed = original_committed - validation_started
            total_elapsed = original_committed - capture_started
            process_started = diagnostic_timing.get("subprocess_started", remote_started)
            process_returned = diagnostic_timing.get(
                "subprocess_returned", remote_completed
            )
            lock_wait_elapsed = max(0.0, process_started - remote_started)
            subprocess_elapsed = max(0.0, process_returned - process_started)
            response_elapsed = max(0.0, remote_completed - process_returned)
            first_file_elapsed = max(0.0, file_first_detected - file_started)
            stable_elapsed = max(0.0, file_stable - file_first_detected)
            finalize_elapsed = max(0.0, original_committed - jpeg_validated)
            self._logger.info(
                "capture_timeline: command=%s, session=%s, cut=%s, attempt=%s, "
                "request_started=%s, remote_process_start=%s, remote_return=%s, "
                "file_first_detected=%s, file_stable=%s, jpeg_validated=%s, "
                "original_committed=%s",
                command,
                session_id,
                cut_id,
                attempt_id,
                self._elapsed_timestamp(capture_requested_at, 0.0),
                self._elapsed_timestamp(
                    capture_requested_at, process_started - capture_started
                ),
                self._elapsed_timestamp(
                    capture_requested_at, process_returned - capture_started
                ),
                self._elapsed_timestamp(
                    capture_requested_at, file_first_detected - capture_started
                ),
                self._elapsed_timestamp(
                    capture_requested_at, file_stable - capture_started
                ),
                self._elapsed_timestamp(
                    capture_requested_at, jpeg_validated - capture_started
                ),
                self._elapsed_timestamp(
                    capture_requested_at, original_committed - capture_started
                ),
            )
            self._logger.info(
                "capture_timing: command=%s, session=%s, cut=%s, attempt=%s, "
                "remote=%.3fs, lock_wait=%.3fs, subprocess=%.3fs, "
                "response_parse=%.3fs, first_file=%.3fs, stable=%.3fs, "
                "file_wait=%.3fs, validation=%.3fs, finalize=%.3fs, total=%.3fs",
                command,
                session_id,
                cut_id,
                attempt_id,
                remote_elapsed,
                lock_wait_elapsed,
                subprocess_elapsed,
                response_elapsed,
                first_file_elapsed,
                stable_elapsed,
                file_elapsed,
                validation_elapsed,
                finalize_elapsed,
                total_elapsed,
            )
            self._logger.info(
                "실제 촬영 JPEG 저장 완료: path=%s, remote=%.3fs, file_wait=%.3fs, "
                "validation=%.3fs, total=%.3fs",
                target_path,
                remote_elapsed,
                file_elapsed,
                validation_elapsed,
                total_elapsed,
            )
            return target_path
        except InterruptedError:
            self._connected = False
            self._prepared = False
            self._ready = False
            raise
        except Exception as exc:
            self._connected = False
            self._prepared = False
            self._ready = False
            ambiguous = isinstance(exc, DigiCamControlCommandError) and exc.ambiguous
            self._restart_required = ambiguous
            self._failure_process_identity = (
                self._dcc_process_identity or self._process_identity_provider()
            )
            # An explicit DCC error means its command has returned. Some DCC
            # versions nevertheless leave lastcaptured='-' behind; permit that
            # stale marker once after a successful reconnect.
            self._allow_stale_busy_once = not ambiguous
            self._logger.exception(
                "실제 촬영 실패: command=%s, session=%s, cut=%s, attempt=%s, "
                "restart_required=%s, process=%s, elapsed=%.3fs",
                command,
                session_id,
                cut_id,
                attempt_id,
                self._restart_required,
                self._failure_process_identity,
                time.monotonic() - capture_started,
            )
            if isinstance(exc, CameraError):
                detail = str(exc)
            else:
                detail = (
                    "촬영 파일을 저장하지 못했습니다. 저장 공간과 폴더 권한을 확인해 주세요."
                )
            recovery = (
                "digiCamControl을 완전히 재시작한 뒤 '다시 시도'를 눌러 주세요."
                if ambiguous
                else "카메라 연결을 확인한 뒤 '다시 시도'를 눌러 주세요."
            )
            raise CameraError(
                detail + "\n이미 저장된 사진은 보존됩니다. " + recovery
            ) from exc

    @staticmethod
    def _quick_verify_jpeg(path: Path) -> None:
        with Image.open(path) as image:
            if image.format != "JPEG":
                raise ValueError("JPEG 파일이 아닙니다.")
            image.verify()

    @staticmethod
    def _wall_timestamp(value: float) -> str:
        return datetime.fromtimestamp(value).astimezone().isoformat(timespec="milliseconds")

    @classmethod
    def _elapsed_timestamp(cls, started_at: float, elapsed: float) -> str:
        return cls._wall_timestamp(started_at + max(0.0, elapsed))

    def _wait_for_file(self, path: Path) -> tuple[float, float]:
        deadline = time.monotonic() + self.file_timeout
        last_stat = None
        stable_since = time.monotonic()
        first_detected = None
        while time.monotonic() < deadline:
            if self._cancel_requested.is_set():
                raise InterruptedError("촬영이 취소되었습니다.")
            try:
                stat = path.stat()
                if first_detected is None:
                    first_detected = time.monotonic()
                state = (stat.st_size, stat.st_mtime_ns)
                if state != last_stat:
                    last_stat, stable_since = state, time.monotonic()
                elif stat.st_size and time.monotonic() - stable_since >= 0.25:
                    self._quick_verify_jpeg(path)
                    stable_completed = time.monotonic()
                    return first_detected, stable_completed
            except (OSError, ValueError, SyntaxError):
                pass
            time.sleep(0.05)
        raise CameraError(
            "읽을 수 있는 JPEG 파일이 제한 시간 안에 도착하지 않았습니다. "
            "JPEG 화질·다운로드/파일명 설정을 확인해 주세요."
        )

    def disconnect(self) -> None:
        self._connected = False
        self._prepared = False
        self._ready = False

    def reconnect(self) -> None:
        deadline = time.monotonic() + self.recovery_timeout
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                self.disconnect()
                self.connect()
                if self._restart_required:
                    current_identity = self._dcc_process_identity
                    if self._identity_changed(
                        self._failure_process_identity, current_identity
                    ):
                        self._restart_required = False
                        self._allow_stale_busy_once = True
                    else:
                        last_captured = self._command("get lastcaptured")
                        if last_captured == "-":
                            raise CameraError(
                                "이전 촬영 명령이 아직 digiCamControl에서 진행 중입니다."
                            )
                        self._restart_required = False
                self._prepared = False
                self._ready = False
                self._cancel_requested.clear()
                self._logger.info("카메라 복구 성공")
                return
            except Exception as exc:
                last_error = exc
                self._connected = False
                self._ready = False
                time.sleep(0.5)
        self._logger.error("카메라 복구 시간 초과", exc_info=last_error)
        raise CameraError(
            "카메라를 복구하지 못했습니다. digiCamControl을 완전히 종료한 뒤 다시 실행하고, "
            "EOS 80D가 표시될 때까지 기다린 후 다시 시도해 주세요."
        ) from last_error

    def cancel_pending_operation(self) -> None:
        # subprocess.run itself cannot abort DCC's in-process capture safely.
        # This flag prevents a late file from being promoted after the command
        # returns and lets file waiting stop promptly.
        self._cancel_requested.set()

    def is_connected(self) -> bool:
        return self._connected

    def is_ready(self) -> bool:
        return self._connected and self._ready

    def start_live_view(self) -> None:
        pass  # Deferred until the capture path is stable on event hardware.

    def stop_live_view(self) -> None:
        pass

    def is_live_view_active(self) -> bool:
        return False
