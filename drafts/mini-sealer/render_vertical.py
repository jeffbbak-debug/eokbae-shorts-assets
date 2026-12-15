import re,subprocess as sp, pathlib, sys
if not pathlib.Path("aoede.wav").exists(): sys.exit("Provide the 20-second 1256 Gemini Aoede narration as aoede.wav")
sp.run(["ffmpeg","-y","-v","error","-i","aoede.wav","-af","apad,atrim=duration=20,loudnorm=I=-16:TP=-1.5:LRA=7","-ar","48000","voice.wav"],check=True)
from PIL import Image,ImageDraw,ImageFont
FONT_XB='ExtraBold.otf'
FONT_B='Bold.otf'
W=1080
BAND_TOP, BAND_BOT = 1350, 1470
BAND_TEXT_CY = 1400
BAND_ALPHA = 225
BAND_FONT = 64
BAND_MIN_FONT = 48
BAND_SAFE_L, BAND_SAFE_R = 90, 930
def font(size, xb=False):
    return ImageFont.truetype(FONT_XB if xb else FONT_B, size)


def fit_size(lines, max_w, start, floor, xb=False):
    size = start
    while size >= floor:
        f = font(size, xb)
        if max(f.getlength(l) for l in lines) <= max_w:
            return size
        size -= 1
    return floor



def draw_band(img, line, size=BAND_FONT):
    d = ImageDraw.Draw(img, "RGBA")
    has_profile = bool(re.search(r"프로필\s*\d+번", line))
    max_text_w = (BAND_SAFE_R - BAND_SAFE_L) - 72
    size = fit_size([line], max_text_w, size, BAND_MIN_FONT, xb=has_profile)
    f = font(size, xb=has_profile)
    line_h = int(size * 1.18)
    tw = f.getlength(line)
    pad_x, pad_y = 36, 18
    box_w = tw + pad_x * 2
    box_h = line_h + pad_y * 2
    bx0 = (W - box_w) / 2
    if bx0 + box_w > BAND_SAFE_R:
        bx0 = BAND_SAFE_R - box_w
    by0 = BAND_TEXT_CY - box_h / 2
    bg = (255, 224, 0, 240) if has_profile else (255, 255, 255, BAND_ALPHA)
    d.rounded_rectangle([bx0, by0, bx0 + box_w, by0 + box_h], radius=18, fill=bg)
    tx = bx0 + pad_x
    ty = by0 + pad_y - size * 0.08
    if has_profile:
        m = re.search(r"(프로필\s*\d+번)", line)
        pre, mid, post = line[:m.start()], m.group(1), line[m.end():]
        cx = tx
        for part, col in ((pre, (17, 17, 17, 255)), (mid, (215, 35, 20, 255)), (post, (17, 17, 17, 255))):
            if part:
                d.text((cx, ty), part, font=f, fill=col)
                cx += f.getlength(part)
    else:
        d.text((tx, ty), line, font=f, fill=(17, 17, 17, 255))
    wf = font(26, xb=False)
    wm = "@eokbae_item"
    wx = (W - wf.getlength(wm)) / 2
    d.text((wx, by0 + box_h + 10), wm, font=wf, fill=(255, 255, 255, 175))
    ad_f = font(28, xb=False)
    ad_txt = "[광고]"
    ad_x = W - 48 - ad_f.getlength(ad_txt)
    ad_y = 115
    d.text((ad_x + 1, ad_y + 1), ad_txt, font=ad_f, fill=(0, 0, 0, 85))
    d.text((ad_x, ad_y), ad_txt, font=ad_f, fill=(255, 255, 255, 145))



shots=[(610,689,78,125,87),(152,236,69,119,156),(241,309,52,153,143),(877,961,62,54,72),(1126,1181,33,207,220),(1195,1245,38,126,122),(1246,1314,79,0,42),(1314,1360,84,120,158),(1360,1400,65,163,155),(1007,1116,40,101,123)]
# finish with magnet
shots[6:]=[(1246,1314,79,0,42),(1314,1354,70,115,158),(1354,1400,80,158,158),(1042,1117,39,110,110)]
shots.insert(4,shots.pop())
assert sum(x[2] for x in shots)==600
captions=[(0,'먹다 남은 과자'),(33,'아직도 집게로 막으세요?'),(78,'이게 미니 실링기예요'),(147,'봉지 두께에 맞춰'),(199,'꾹 누르면 열로 밀봉돼요'),(300,'뜯을 땐 내장 커터로 쓱!'),(371,'충전은 C타입으로'),(450,'다 쓰면 자석으로 냉장고에 착!'),(511,'프로필 1256번 검색해 보세요')]
for i,(_,s) in enumerate(captions):
 BAND_TEXT_CY=420 if i==6 else 1400
 im=Image.new('RGBA',(1080,1920));draw_band(im,s);im.save(f'v{i}.png')
fs=[]
for i,(a,b,n,x,y) in enumerate(shots):
 fs.append(f'[0:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,crop=494:878:{x}+({y}-{x})*n/{b-a}:0,setpts=PTS*{n/(b-a)},fps=30,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},setpts=PTS-STARTPTS[c{i}]')
fs.append(''.join(f'[c{i}]' for i in range(len(shots)))+'concat=n=10:v=1:a=0,settb=1/30,setpts=N,scale=1080:1920:flags=lanczos,setsar=1[base0]')
inputs=[]
for i,(start,s) in enumerate(captions):
 end=captions[i+1][0] if i+1<len(captions) else 600
 inputs+=['-i',f'v{i}.png'];fs.append(f"[base{i}][{i+1}:v]overlay=0:0:enable='between(n,{start},{end-1})'[base{i+1}]")
sp.run(['ffmpeg','-v','error','-y','-filter_complex_threads','3','-i','raw.mp4']+inputs+['-i','voice.wav','-filter_complex',';'.join(fs),'-map','[base9]','-map','10:a','-c:a','aac','-ac','2','-b:a','128k','-c:v','libx264','-threads','4','-preset','veryfast','-crf','18','-g','30','-r','30','-pix_fmt','yuv420p','-movflags','+faststart','1256-narrated.mp4'],check=True)
