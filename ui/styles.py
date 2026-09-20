APP_STYLE = """
QWidget {
    background: #171717;
    color: #f5f5f5;
    font-family: "Malgun Gothic";
}
QLabel { background: transparent; }
QLabel#title {
    font-size: 42px;
    font-weight: 800;
    letter-spacing: 3px;
}
QLabel#subtitle { font-size: 22px; color: #a3a3a3; }
QLabel#waitingTitle {
    font-size: 78px;
    font-weight: 900;
    letter-spacing: 5px;
    color: #f7f7f7;
}
QLabel#waitingTitle[alluraFont="true"] {
    font-family: "Allura";
    font-size: 112px;
    font-weight: 400;
    letter-spacing: 1px;
}
QLabel#waitingSubtitle { font-size: 23px; color: #ababab; }
QLabel#waitingPrompt {
    font-size: 27px;
    font-weight: 700;
    color: #e2e2e2;
}
QLabel#waitingPrompt[startEnabled="false"] { color: #777777; }
QLabel#sideCountdown { font-size: 128px; font-weight: 900; color: #f5c542; }
QLabel#progressCaption { font-size: 18px; color: #a3a3a3; }
QLabel#sideProgress { font-size: 42px; font-weight: 900; color: #f5f5f5; }
QLabel#preview {
    background: #111111;
    border: 2px solid #333333;
    border-radius: 18px;
    color: #737373;
}
QFrame#preview {
    background: #111111;
    border: 2px solid #333333;
    border-radius: 18px;
}
QLabel#previewPlaceholder { color: #737373; font-size: 20px; }
QLabel#resultPreview { background: transparent; color: #737373; }
QFrame#resultActionPanel {
    background: #202020;
    border: 1px solid #343434;
    border-radius: 20px;
}
QFrame#stepActionPanel {
    background: #202020;
    border: 1px solid #343434;
    border-radius: 20px;
}
QFrame#resultPrintPanel {
    background: #272727;
    border: 1px solid #3a3a3a;
    border-radius: 16px;
}
QLabel#resultSavedStatus {
    color: #f2f2f2;
    font-size: 22px;
    font-weight: 700;
}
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
QPushButton:pressed { background: #d4d4d4; }
QPushButton:disabled { background: #3a3a3a; color: #858585; }
QPushButton#secondary { background: #303030; color: #eeeeee; }
QPushButton#secondary:hover { background: #3a3a3a; }
QPushButton#secondary[contactAddButton="true"] {
    min-height: 56px;
    max-height: 58px;
    font-size: 22px;
}
QPushButton#compactSecondary {
    min-width: 210px;
    max-width: 260px;
    min-height: 48px;
    padding: 4px 20px;
    border: 1px solid #4a4a4a;
    border-radius: 12px;
    background: #292929;
    color: #d5d5d5;
    font-size: 18px;
    font-weight: 700;
}
QPushButton#compactSecondary:hover { background: #353535; border-color: #707070; }
QPushButton#adminButton {
    min-height: 30px;
    padding: 3px 12px;
    border: 1px solid #333333;
    border-radius: 8px;
    background: #1c1c1c;
    color: #777777;
    font-size: 13px;
    font-weight: 500;
}
QMessageBox#userMessageBox {
    background: #222222;
}
QLabel#userDialogTitle {
    color: #ffffff;
    font-size: 25px;
    font-weight: 800;
    padding: 4px 0 8px 0;
}
QLabel#userDialogBody {
    color: #d0d0d0;
    font-size: 20px;
    padding: 2px 0 8px 0;
}
QPushButton#userDialogButton {
    min-width: 136px;
    min-height: 58px;
    padding: 4px 24px;
    border-radius: 12px;
    font-size: 20px;
}
QPushButton#quietButton {
    min-height: 46px;
    padding: 2px 12px;
    border: 1px solid #363636;
    border-radius: 10px;
    background: #1c1c1c;
    color: #8f8f8f;
    font-size: 15px;
    font-weight: 600;
}
QLabel#statusOk { color: #777777; font-size: 14px; }
QLabel#statusBad { color: #686868; font-size: 14px; }
QLabel#statusPending { color: #a3a3a3; font-size: 14px; }
QLabel#error {
    background: #242424;
    color: #f0f0f1;
    border: 1px solid #4a4a4a;
    border-radius: 10px;
    padding: 14px;
    font-size: 17px;
}
QFrame#layoutCard {
    background: #222222;
    border: 3px solid #3a3a3a;
    border-radius: 20px;
}
QFrame#layoutCard:hover { border-color: #777777; }
QFrame#layoutCard[cardSelected="true"] {
    background: #292929;
    border-color: #ffffff;
}
QFrame#frameDesignCard {
    background: #222222;
    border: 3px solid #3a3a3a;
    border-radius: 18px;
}
QFrame#frameDesignCard:hover { border-color: #777777; }
QFrame#frameDesignCard[cardSelected="true"] {
    background: #292929;
    border-color: #ffffff;
}
QLabel#frameDesignThumbnail {
    background: #484848;
    border-radius: 10px;
    color: #b0b0b0;
}
QScrollArea#frameCardScroll, QScrollArea#photoCardScroll {
    background: transparent;
    border: none;
}
QScrollArea#frameCardScroll > QWidget > QWidget,
QScrollArea#photoCardScroll > QWidget > QWidget { background: transparent; }
QScrollBar:horizontal {
    height: 18px;
    background: #242424;
    border-radius: 9px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    min-width: 70px;
    background: #707070;
    border-radius: 7px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar:vertical {
    width: 18px;
    background: #242424;
    border-radius: 9px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    min-height: 70px;
    background: #707070;
    border-radius: 7px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QLabel#designCheck { color: #ffffff; font-size: 16px; font-weight: 800; }
QLabel#cardTitle { font-size: 26px; font-weight: 800; }
QLabel#cardDescription { font-size: 16px; color: #a3a3a3; }
QLabel#layoutCardDescription { font-size: 15px; color: #8f8f8f; }
QLabel#cutGuide { font-size: 17px; color: #a3a3a3; }
QLabel#printStatus { min-height: 28px; color: #d8d8d8; font-size: 17px; }
QWidget#settingsPanel {
    background: #222222;
    border: 1px solid #3a3a3a;
    border-radius: 18px;
}
QWidget#contactStatsPanel {
    background: #222222;
    border: 1px solid #3a3a3a;
    border-radius: 18px;
}
QLabel#contactStatsHeading { font-size: 25px; font-weight: 800; color: #ffffff; }
QLabel#contactStat { font-size: 20px; color: #d0d0d0; }
QWidget#settingsPanel QLabel { font-size: 20px; color: #d7d7d7; }
QCheckBox#operatorCheckBox {
    min-height: 48px;
    spacing: 14px;
    color: #eeeeee;
    font-size: 19px;
}
QSpinBox {
    min-height: 54px;
    min-width: 150px;
    padding: 0 14px;
    border: 1px solid #444444;
    border-radius: 10px;
    background: #1b1b1b;
    color: #ffffff;
    font-size: 22px;
    font-weight: 700;
}
QLabel#settingsNote { color: #8f8f8f; font-size: 16px; }
QFrame#photoChoiceCard {
    background: #222222;
    border: 2px solid #3a3a3a;
    border-radius: 14px;
}
QFrame#photoChoiceCard:hover { border-color: #777777; }
QFrame#photoChoiceCard[photoSelected="true"] { border-color: #d9d9d9; }
QLabel#photoThumbnail { background: #111111; border-radius: 8px; }
QFrame#photoSelectionOverlay {
    background: rgba(0, 0, 0, 68);
    border: none;
    border-radius: 8px;
}
QLabel#selectionBadge {
    min-width: 42px;
    min-height: 42px;
    max-width: 42px;
    max-height: 42px;
    border: 2px solid #ffffff;
    border-radius: 21px;
    background: rgba(30, 30, 30, 220);
    color: #ffffff;
    font-size: 21px;
    font-weight: 900;
}
QLabel#selectionStatus { color: #d0d0d0; font-size: 20px; }
QLabel#previewTitle { color: #d0d0d0; font-size: 18px; font-weight: 700; }
QLabel#finalFramePreview {
    background: #303030;
    border: 1px solid #3a3a3a;
    border-radius: 14px;
    color: #858585;
}
QLabel#frameLargePreview {
    background: #303030;
    border: 1px solid #3a3a3a;
    border-radius: 14px;
    color: #858585;
}
QLabel#filterLabel { color: #bdbdbd; font-size: 17px; font-weight: 700; }
QPushButton#filterButton {
    min-width: 90px;
    min-height: 46px;
    padding: 4px 14px;
    border: 1px solid #484848;
    border-radius: 12px;
    background: #292929;
    color: #d5d5d5;
    font-size: 17px;
    font-weight: 700;
}
QPushButton#filterButton[filterSelected="true"] {
    background: #f4f4f4;
    border-color: #f4f4f4;
    color: #090909;
}
QLabel#copyTitle { color: #bdbdbd; font-size: 20px; font-weight: 700; }
QLabel#copyCount { min-width: 68px; color: #ffffff; font-size: 36px; font-weight: 800; }
  QLabel#deliveryStatus { min-height: 30px; color: #d8d8d8; font-size: 17px; }
  QFrame#resultQrPanel { background: #292929; border: 1px solid #3c3c3c; border-radius: 12px; }
  QLabel#qrTitle { color: #f2f2f2; font-size: 18px; font-weight: 700; }
  QLabel#qrImage { background: #ffffff; border: 6px solid #ffffff; border-radius: 6px; }
  QLabel#qrGuide { color: #bdbdbd; font-size: 14px; }
QLabel#contactTitle { font-size: 28px; font-weight: 800; }
QLineEdit#contactInput {
    min-height: 58px;
    padding: 0 16px;
    border: 2px solid #444444;
    border-radius: 12px;
    background: #222222;
    color: #ffffff;
    font-size: 22px;
}
QLineEdit#contactInput:focus { border-color: #ffffff; }
QLineEdit#contactInput[contactActive="true"] {
    background: #292929;
    border-color: #ffffff;
}
QPushButton#contactDeleteButton {
    min-width: 82px;
    min-height: 58px;
    padding: 0 14px;
    border-radius: 12px;
    background: #303030;
    color: #eeeeee;
    font-size: 18px;
}
QPushButton#keypadButton, QPushButton#keypadActionButton {
    min-width: 88px;
    min-height: 68px;
    padding: 0;
    border-radius: 12px;
    background: #303030;
    color: #ffffff;
    font-size: 28px;
    font-weight: 800;
}
QPushButton#keypadButton:hover, QPushButton#keypadActionButton:hover {
    background: #3b3b3b;
}
QPushButton#keypadActionButton { font-size: 21px; color: #dddddd; }
QCheckBox#contactConsent { spacing: 18px; font-size: 18px; color: #e2e2e2; }
QPushButton#copyButton {
    min-width: 78px;
    max-width: 78px;
    min-height: 70px;
    max-height: 70px;
    padding: 0;
    border-radius: 12px;
    font-size: 34px;
}
"""
