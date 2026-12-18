"""Shows the preview window. execute_file.py runs this as a separate process.

OpenCV's window libraries (Qt) can crash Blender on Linux when they are loaded
into the same process, so the window has to live outside of it.

Usage: python preview.py <packages folder>
Reads frames from stdin: height and width as two 32-bit integers, then the BGR
pixels. Exits with ESC_PRESSED when the user presses ESC.
"""
import struct
import sys

HEADER = struct.Struct("<II")
ESC_PRESSED = 10


def main():
    sys.path.append(sys.argv[1])
    import cv2
    import numpy as np

    stream = sys.stdin.buffer
    while True:
        header = stream.read(HEADER.size)
        if len(header) < HEADER.size:
            return 0
        height, width = HEADER.unpack(header)
        data = stream.read(height * width * 3)
        if len(data) < height * width * 3:
            return 0
        image = np.frombuffer(data, np.uint8).reshape(height, width, 3)
        cv2.imshow('MediaPipe Pose', image)
        if cv2.waitKey(30) & 0xFF == 27:
            return ESC_PRESSED


if __name__ == "__main__":
    sys.exit(main())
