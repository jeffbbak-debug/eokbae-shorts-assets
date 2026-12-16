"""Eokbae captions. One opaque white card, black Noto Sans KR Regular."""
import numpy as np, cv2,os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from functools import lru_cache
W,H=1080,1920
fontfile=os.environ.get("EOKBAE_FONT",os.path.join(os.path.dirname(__file__),'NotoSansKR[wght].ttf'))
@lru_cache(None)
def font(s):
 f=ImageFont.truetype(fontfile,s)
 assert f.getname()[0]=='Noto Sans KR', f.getname()
 f.set_variation_by_axes([400])
 return f
def merge(im):
 a=np.array(im);alpha=a[:,:,3:4]/255
 return (a[:,:,2::-1]*alpha).round().astype('uint8'),np.repeat(255-a[:,:,3:4],3,axis=2)
def centered(im,xy,txt,size,color):
 ft=font(size);d=ImageDraw.Draw(im)
 x,y=xy
 a,b,c,e=ft.getbbox('한글',anchor='mm')
 d.text((x,round(y-(b+e)/2)),txt,font=ft,anchor='mm',fill=color,stroke_width=0)
def secondary(im,xy,txt,size,opacity):
 shadow=Image.new('RGBA',im.size)
 centered(shadow,(xy[0],xy[1]+2),txt,size,(0,0,0,235))
 im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)))
 centered(im,xy,txt,size,(255,255,255,opacity))
@lru_cache(40)
def caption(txt,priority=False):
 txt=txt.replace('|','')
 im=Image.new('RGBA',(W,410));size=74
 width=font(size).getlength(txt)
 assert width<=861,(txt,width,'split into two cues')
 half=round(width/2)+42
 rect=(540-half,182,540+half,308)
 sh=Image.new('RGBA',im.size)
 ImageDraw.Draw(sh).rounded_rectangle((rect[0],186,rect[2],312),21,(0,0,0,72))
 im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
 ImageDraw.Draw(im).rounded_rectangle(rect,21,(255,255,255,255))
 centered(im,(540,245),txt,size,(0,0,0,255))
 secondary(im,(540,349),'억배 살림템',36,255)
 return merge(im)
@lru_cache(1)
def ad():
 im=Image.new('RGBA',(W,160))
 secondary(im,(951,98),'[광고]',39,211)
 return merge(im)
def stamp(dst,pair):
 fg,inv=pair
 cv2.multiply(dst,inv,dst,scale=1/255)
 cv2.add(dst,fg,dst)
def overlay(frame,number,text,opening=False,closing=False):
 stamp(frame[:160],ad())
 stamp(frame[1075:1485],caption(text))
