APP_STYLE = """
QWidget {
    background: #10141d;
    color: #f7f7f8;
    font-family: "Malgun Gothic";
}
QLabel#title {
    font-size: 42px;
    font-weight: 800;
    letter-spacing: 3px;
}
QLabel#subtitle { font-size: 22px; color: #b9c0ce; }
QLabel#countdown { font-size: 180px; font-weight: 900; color: #ffd166; }
QLabel#progress { font-size: 34px; font-weight: 700; }
QLabel#preview {
    background: #080b10;
    border: 2px solid #31394a;
    border-radius: 18px;
    color: #737d90;
}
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
"""
