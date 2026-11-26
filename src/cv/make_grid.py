import sys
import cv2
print(sys.argv[1])
img = cv2.imread(sys.argv[1])
step = int(sys.argv[2]) if len(sys.argv) > 2 else 10
H, W = img.shape[:2]
grid = img.copy()

for x in range(0, W, step):
    cv2.line(grid, (x, 0), (x, H), (0, 0, 255), 1)
    if x % (step * 2) == 0:
        cv2.putText(grid, str(x), (x + 2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
for y in range(0, H, step):
    cv2.line(grid, (0, y), (W, y), (255, 0, 0), 1)
    if y % (step * 2) == 0:
        cv2.putText(grid, str(y), (2, y - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 0), 1)

cv2.imwrite("grid.png", grid)
print(f"image is {W} x {H}; grid every {step}px saved to grid.png")