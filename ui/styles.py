APP_STYLE = """
QWidget {
    background: #0a0a0b;
    color: #f4f4f4;
    font-family: "Malgun Gothic";
}
QLabel { background: transparent; }
QLabel#title {
    font-size: 42px;
    font-weight: 800;
    letter-spacing: 3px;
}
QLabel#subtitle { font-size: 22px; color: #a1a1a6; }
QLabel#sideCountdown { font-size: 128px; font-weight: 900; color: #f5c542; }
QLabel#progressCaption { font-size: 15px; color: #85858b; }
QLabel#sideProgress { font-size: 34px; font-weight: 800; color: #f4f4f4; }
QLabel#preview {
    background: #050505;
    border: 2px solid #2c2c30;
    border-radius: 18px;
    color: #77777d;
}
QFrame#preview {
    background: #050505;
    border: 2px solid #2c2c30;
    border-radius: 18px;
}
QLabel#previewPlaceholder { color: #77777d; font-size: 20px; }
QPushButton {
    min-height: 64px;
    padding: 8px 30px;
    border: none;
    border-radius: 16px;
    background: #f4f4f4;
    color: #090909;
    font-size: 25px;
    font-weight: 800;
}
QPushButton:hover { background: #ffffff; }
QPushButton:pressed { background: #d5d5d7; }
QPushButton:disabled { background: #3a3a3e; color: #85858b; }
QPushButton#secondary { background: #29292d; color: #eeeeef; }
QPushButton#secondary:hover { background: #35353a; }
QPushButton#adminButton {
    min-height: 30px;
    padding: 3px 12px;
    border: 1px solid #2c2c30;
    border-radius: 8px;
    background: #111113;
    color: #77777d;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#quietButton {
    min-height: 46px;
    padding: 2px 12px;
    border: 1px solid #303034;
    border-radius: 10px;
    background: #111113;
    color: #8f8f95;
    font-size: 15px;
    font-weight: 600;
}
QLabel#statusOk { color: #c9c9cc; font-size: 18px; }
QLabel#statusBad { color: #8d8d92; font-size: 18px; }
QLabel#error {
    background: #242427;
    color: #f0f0f1;
    border: 1px solid #4a4a50;
    border-radius: 10px;
    padding: 14px;
    font-size: 17px;
}
QFrame#layoutCard {
    background: #151517;
    border: 3px solid #303034;
    border-radius: 20px;
}
QFrame#layoutCard:hover { border-color: #77777d; }
QFrame#layoutCard[cardSelected="true"] {
    background: #1d1d20;
    border-color: #ffffff;
}
QFrame#frameDesignCard {
    background: #151517;
    border: 3px solid #303034;
    border-radius: 18px;
}
QFrame#frameDesignCard:hover { border-color: #77777d; }
QFrame#frameDesignCard[cardSelected="true"] {
    background: #1d1d20;
    border-color: #ffffff;
}
QLabel#frameDesignThumbnail {
    background: #09090a;
    border-radius: 10px;
    color: #77777d;
}
QLabel#designCheck { color: #ffffff; font-size: 16px; font-weight: 800; }
QLabel#cardTitle { font-size: 26px; font-weight: 800; }
QLabel#cardDescription { font-size: 16px; color: #a1a1a6; }
QLabel#printStatus { min-height: 28px; color: #f4f4f4; font-size: 18px; }
QWidget#settingsPanel {
    background: #151517;
    border: 1px solid #303034;
    border-radius: 18px;
}
QWidget#settingsPanel QLabel { font-size: 20px; color: #d7d7da; }
QSpinBox {
    min-height: 54px;
    min-width: 150px;
    padding: 0 14px;
    border: 1px solid #444449;
    border-radius: 10px;
    background: #0f0f11;
    color: #ffffff;
    font-size: 22px;
    font-weight: 700;
}
QLabel#settingsNote { color: #8f8f95; font-size: 16px; }
QFrame#photoChoiceCard {
    background: #151517;
    border: 2px solid #303034;
    border-radius: 14px;
}
QFrame#photoChoiceCard:hover { border-color: #77777d; }
QFrame#photoChoiceCard[photoSelected="true"] { border-color: #ffffff; }
QLabel#photoThumbnail { background: #09090a; border-radius: 8px; }
QLabel#selectionBadge {
    min-height: 30px;
    border-radius: 8px;
    background: #ffffff;
    color: #090909;
    font-size: 17px;
    font-weight: 900;
}
QLabel#selectionStatus { color: #d0d0d3; font-size: 18px; }
QLabel#previewTitle { color: #d0d0d3; font-size: 18px; font-weight: 700; }
QLabel#finalFramePreview {
    background: #111113;
    border: 2px solid #303034;
    border-radius: 14px;
    color: #85858b;
    padding: 8px;
}
QLabel#copyTitle { color: #a1a1a6; font-size: 17px; }
QLabel#copyCount { min-width: 52px; color: #ffffff; font-size: 28px; font-weight: 800; }
QPushButton#copyButton {
    min-width: 64px;
    max-width: 64px;
    min-height: 58px;
    padding: 0;
    border-radius: 12px;
    font-size: 26px;
}
"""
