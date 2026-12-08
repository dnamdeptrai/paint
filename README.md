# Ve bang tay

Ung dung Python dung webcam de chon mau vat the va ve bang ngon tay.

## Cai dat

Can Python 3.10-3.12 va webcam. Tren macOS, lenh `python` co the khong duoc cai san; hay dung `python3.12` de tao moi truong ao.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Neu may khong co lenh `python3.12`, kiem tra `python3 --version` va thay `python3.12` o lenh dau bang `python3` neu phien ban nam trong khoang 3.10-3.12.

Ung dung dung MediaPipe Hands API (`mp.solutions`), nen can MediaPipe `0.10.21`; `requirements.txt` da ghim phien ban nay de tranh cac ban moi hon khong tuong thich.

Tren Windows, tao moi truong bang `py -3.12 -m venv .venv` va kich hoat bang `.venv\Scripts\activate`.

## Cau truc ma nguon

- `app.py`: mo camera, dieu phoi cac che do, ve giao dien va xu ly phim tat.
- `hand_gestures.py`: phan tich landmark MediaPipe va nhan dien cu chi tay.
- `color_processing.py`: lay mau chu dao tu vung camera va loc mau qua nhieu frame.

## Cach su dung

1. Dua mot ban tay vao khung camera.
2. Giu ngon tro va ngon giua duoi len, cac ngon con lai gap, khoang mot giay de vao che do chon mau.
3. Dua vat vao khung vang nho o giua camera va giu yen khoang 2-3 giay de nhan mau.
4. Giu rieng ngon tro de ve tren bang ben phai. Ha ngon tro xuong de ngung net ve.
5. Bam `Z` de hoan tac net ve gan nhat, `C` de xoa toan bo bang, hoac `Q` / `Esc` de thoat.

Ung dung phan tich mau trong khung 100x100 pixel o giua camera. Dat vat sao cho mau chinh chiem phan lon khung vang.

## Meo nhan dien cu chi

- Huong long ban tay ve phia camera, giu ca ban tay trong khung va cac ngon tay tach ro nhau.
- Giu ban tay yen, duoi ngon dung cu chi ro rang; ung dung xac nhan cu chi tren nhieu khung hinh de giam nhap nhay.
- Dung noi du sang, tranh nguoc sang; nen co mau nen tuong phan voi ban tay.
- Neu tay o xa, dua tay lai gan camera de MediaPipe nhin ro cac khop ngon.

Ung dung xac dinh ngon duoi dua tren huong cac dot ngon ca trong anh lan chieu sau, roi yeu cau cu chi on dinh tren it nhat 7/9 khung hinh truoc khi nhan lenh. Thanh trang thai hien T (tro), G (giua), A (ap ut), U (ut); dau `+` la duoi, `-` la gap. Bam `C` chi xoa bang ve, khong doi mau but.

Tren macOS, neu dung iPhone lam webcam, mo quyen Camera cho Terminal hoac VS Code tai **System Settings > Privacy & Security > Camera**. Ung dung tu thu camera index `0` den `5`; de chon thu cong camera iPhone, chay `PAINT_CAMERA_INDEX=1 python app.py` (thu `2` neu can). iPhone Continuity Camera can duoc macOS nhan dien va hien trong danh sach camera.
