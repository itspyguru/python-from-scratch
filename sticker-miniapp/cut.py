from PIL import Image

import stickers

image = Image.open("raw.png")
step1 = stickers.cut_out(image)
step1.save("step1_cut.png")
step2 = stickers.add_outline(step1)
step2.save("step2_outline.png")
step3 = stickers.fit(step2)
step3.save("step3_fit.png")
webp = stickers.to_webp(step3)
open("sticker.webp", "wb").write(webp)
print("sticker.webp:", len(webp) // 1024, "KB")
