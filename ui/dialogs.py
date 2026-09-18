from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMessageBox, QWidget


USER_DIALOG_MINIMUM_WIDTH = 560
USER_DIALOG_CONTENT_WIDTH = 430


def configure_user_message_box(dialog: QMessageBox) -> QMessageBox:
    """Apply the shared touch-friendly presentation to a user-facing popup."""
    dialog.setObjectName("userMessageBox")
    dialog.setMinimumWidth(USER_DIALOG_MINIMUM_WIDTH)

    title_label = dialog.findChild(QLabel, "qt_msgbox_label")
    if title_label is not None:
        title_label.setObjectName("userDialogTitle")
        title_label.setMinimumWidth(USER_DIALOG_CONTENT_WIDTH)
        title_label.setWordWrap(True)

    body_label = dialog.findChild(QLabel, "qt_msgbox_informativelabel")
    if body_label is not None:
        body_label.setObjectName("userDialogBody")
        body_label.setMinimumWidth(USER_DIALOG_CONTENT_WIDTH)
        body_label.setWordWrap(True)

    layout = dialog.layout()
    if layout is not None:
        layout.setContentsMargins(30, 26, 30, 26)
        layout.setHorizontalSpacing(22)
        layout.setVerticalSpacing(20)

    for button in dialog.buttons():
        button.setObjectName("userDialogButton")
        button.setMinimumSize(136, 58)

    dialog.style().unpolish(dialog)
    dialog.style().polish(dialog)
    return dialog


def ask_user_confirmation(
    parent: QWidget,
    *,
    window_title: str,
    heading: str,
    body: str,
    accept_text: str,
    cancel_text: str = "취소",
    default_accept: bool = False,
) -> bool:
    dialog = QMessageBox(parent)
    dialog.setIcon(QMessageBox.Icon.Question)
    dialog.setWindowTitle(window_title)
    dialog.setText(heading)
    if body:
        dialog.setInformativeText(body)
    cancel_button = dialog.addButton(cancel_text, QMessageBox.ButtonRole.RejectRole)
    accept_button = dialog.addButton(accept_text, QMessageBox.ButtonRole.AcceptRole)
    dialog.setDefaultButton(accept_button if default_accept else cancel_button)
    dialog.setEscapeButton(cancel_button)
    configure_user_message_box(dialog)
    dialog.exec()
    return dialog.clickedButton() is accept_button


def show_user_warning(parent: QWidget, *, window_title: str, message: str) -> None:
    dialog = QMessageBox(parent)
    dialog.setIcon(QMessageBox.Icon.Warning)
    dialog.setWindowTitle(window_title)
    dialog.setText(window_title)
    dialog.setInformativeText(message)
    dialog.addButton("확인", QMessageBox.ButtonRole.AcceptRole)
    configure_user_message_box(dialog)
    dialog.exec()
