import cv2
import tkinter as tk
from tkinter import filedialog, simpledialog
import os
import time

# =========================
# 설정값
# =========================
INIT_BOX_SIZE = 200  # 기본 정사각형 한 변 길이
STEP = 10  # 휠로 변경되는 단위(px)
WINDOW_NAME = "Cropper"


class SquareCropper:
    def __init__(self, img_path):
        self.img = cv2.imread(img_path)
        if self.img is None:
            raise ValueError("이미지를 읽을 수 없습니다: " + img_path)

        self.h, self.w = self.img.shape[:2]
        self.box_size = INIT_BOX_SIZE
        self.cx, self.cy = (
            self.w // 2,
            self.h // 2,
        )  # 정사각형 중심 (초기값: 이미지 중앙)

        self.drawing = False
        self.img_to_show = self.img.copy()

        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_AUTOSIZE)
        cv2.setMouseCallback(WINDOW_NAME, self.on_mouse)

    # 마우스 콜백
    def on_mouse(self, event, x, y, flags, param):
        # 중앙점은 항상 마우스 위치로 이동 (움직일 필요 없다면 이 부분 제거 가능)
        if event == cv2.EVENT_MOUSEMOVE:
            self.cx, self.cy = x, y

        # 휠 업/다운으로 크기 변경 (OpenCV 마우스 휠 이벤트는 OS/버전에 따라 상수 사용)
        # EVENT_MOUSEWHEEL는 flags의 양수/음수로 방향 구분
        if event == cv2.EVENT_MOUSEWHEEL:
            if flags > 0:  # 휠 업
                self.box_size += STEP
            else:  # 휠 다운
                self.box_size -= STEP
            if self.box_size < STEP:
                self.box_size = STEP

        # 왼쪽 버튼 클릭: 현재 박스로 저장
        if event == cv2.EVENT_LBUTTONDOWN:
            self.save_current_crop()

    def draw_box(self):
        self.img_to_show = self.img.copy()
        half = self.box_size // 2
        x1 = max(self.cx - half, 0)
        y1 = max(self.cy - half, 0)
        x2 = min(self.cx + half, self.w - 1)
        y2 = min(self.cy + half, self.h - 1)
        cv2.rectangle(self.img_to_show, (x1, y1), (x2, y2), (0, 255, 0), 2)

    def save_current_crop(self):
        half = self.box_size // 2
        x1 = max(self.cx - half, 0)
        y1 = max(self.cy - half, 0)
        x2 = min(self.cx + half, self.w)
        y2 = min(self.cy + half, self.h)

        crop = self.img[y1:y2, x1:x2]
        if crop.size == 0:
            print("잘못된 영역입니다.")
            return

        # 파일명: crop_타임스탬프.png
        ts = time.strftime("%Y%m%d_%H%M%S")
        save_name = f"crop_{ts}.png"
        cv2.imwrite(save_name, crop)
        print(f"저장 완료: {save_name}")

        # 저장된 이미지 미리보기
        cv2.imshow("Cropped", crop)

    def set_box_size(self, size):
        try:
            size = int(size)
        except ValueError:
            return
        if size < STEP:
            size = STEP
        self.box_size = size

    def run(self):
        while True:
            self.draw_box()
            cv2.imshow(WINDOW_NAME, self.img_to_show)
            key = cv2.waitKey(20) & 0xFF

            # 'q' 종료
            if key == ord("q"):
                break

            # 's' -> 현재 박스 저장 (마우스 클릭 대신 키로도 가능)
            if key == ord("s"):
                self.save_current_crop()

            # 'd' -> 박스 크기 직접 입력
            if key == ord("d"):
                # Tkinter 다이얼로그로 한 변 길이 입력
                root = tk.Tk()
                root.withdraw()
                val = simpledialog.askstring(
                    "정사각형 크기 입력",
                    "정사각형 한 변 길이(px)를 입력하세요:",
                    parent=root,
                )
                root.destroy()
                if val:
                    self.set_box_size(val)

        cv2.destroyAllWindows()


def select_image_file():
    root = tk.Tk()
    root.withdraw()
    path = filedialog.askopenfilename(
        title="이미지 파일 선택",
        filetypes=[
            ("Image files", "*.png *.jpg *.jpeg *.bmp *.gif"),
            ("All files", "*.*"),
        ],
    )
    root.destroy()
    return path


if __name__ == "__main__":
    img_path = select_image_file()
    if not img_path:
        print("이미지 파일이 선택되지 않았습니다.")
    else:
        print("선택된 파일:", img_path)
        cropper = SquareCropper(img_path)
        cropper.run()
