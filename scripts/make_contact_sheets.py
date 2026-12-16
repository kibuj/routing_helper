from pathlib import Path
from PIL import Image, ImageDraw

root = Path("tmp_rendered_course")
pages = sorted(root.glob("page-*.png"))
for batch in range(0, len(pages), 9):
    sheet = Image.new("RGB", (780, 1110), "white")
    draw = ImageDraw.Draw(sheet)
    for index, path in enumerate(pages[batch:batch + 9]):
        image = Image.open(path).convert("RGB")
        image.thumbnail((250, 330))
        column, row = index % 3, index // 3
        x = column * 260 + (250 - image.width) // 2
        y = row * 370 + 30
        sheet.paste(image, (x, y))
        draw.text((column * 260 + 8, row * 370 + 8), str(batch + index + 1), fill="black")
    sheet.save(root / f"contact_{batch // 9 + 1}.png")
