APP_STYLE = """
QWidget {
    background: #10141d;
    color: #f7f7f8;
    font-family: "Malgun Gothic";
}
QLabel { background: transparent; }
QLabel#title {
    font-size: 42px;
    font-weight: 800;
    letter-spacing: 3px;
}
QLabel#subtitle { font-size: 22px; color: #b9c0ce; }
QLabel#sideCountdown { font-size: 128px; font-weight: 900; color: #ffd166; }
QLabel#progressCaption { font-size: 15px; color: #8f99aa; }
QLabel#sideProgress { font-size: 34px; font-weight: 800; color: #f7f7f8; }
QLabel#preview {
    background: #080b10;
    border: 2px solid #31394a;
    border-radius: 18px;
    color: #737d90;
}
QFrame#preview {
    background: #080b10;
    border: 2px solid #31394a;
    border-radius: 18px;
}
QLabel#previewPlaceholder { color: #737d90; font-size: 20px; }
QPushButton {
    min-height: 64px;
    padding: 8px 30px;
    border: none;
    border-radius: 16px;
    background: #f4b942;
    color: #11151d;
    font-size: 25px;
    font-weight: 800;
}
QPushButton:hover { background: #ffd166; }
QPushButton:pressed { background: #dca32e; }
QPushButton:disabled { background: #596171; color: #aeb4bf; }
QPushButton#secondary { background: #31394a; color: #f7f7f8; }
QLabel#statusOk { color: #67df9a; font-size: 18px; }
QLabel#statusBad { color: #ff7b7b; font-size: 18px; }
QLabel#error {
    background: #5a2630;
    color: #ffe8ea;
    border-radius: 10px;
    padding: 14px;
    font-size: 17px;
}
QFrame#layoutCard {
    background: #181e29;
    border: 3px solid #31394a;
    border-radius: 20px;
}
QFrame#layoutCard:hover { border-color: #777f8f; }
QFrame#layoutCard[cardSelected="true"] {
    background: #222633;
    border-color: #ffd166;
}
QLabel#cardTitle { font-size: 26px; font-weight: 800; }
QLabel#cardDescription { font-size: 16px; color: #b9c0ce; }
QLabel#printStatus { min-height: 28px; color: #ffd166; font-size: 18px; }
"""
