from pathlib import Path
from PIL import Image, ImageDraw

root = Path("tmp_rgr_rendered")
pages = sorted(root.glob("page-*.png"))
for batch in range(0, len(pages), 9):
    sheet=Image.new("RGB",(780,1110),"white"); d=ImageDraw.Draw(sheet)
    for i,path in enumerate(pages[batch:batch+9]):
        im=Image.open(path).convert("RGB"); im.thumbnail((250,330))
        c,r=i%3,i//3; x=c*260+(250-im.width)//2; y=r*370+30
        sheet.paste(im,(x,y)); d.text((c*260+8,r*370+8),str(batch+i+1),fill="black")
    sheet.save(root/f"contact_{batch//9+1}.png")
