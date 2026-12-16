"""Eokbae original caption boxes, lower third, Noto Sans KR wght 700."""
import numpy as np, cv2,os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from functools import lru_cache
W,H=1080,1920
gold='#ffe352';white='#fffef8';dark='#1c1c1e'
fontfile=os.environ.get("EOKBAE_FONT",os.path.join(os.path.dirname(__file__),'NotoSansKR[wght].ttf'))
@lru_cache(None)
def font(s):
 f=ImageFont.truetype(fontfile,s)
 assert f.getname()[0]=='Noto Sans KR', f.getname()
 f.set_variation_by_axes([700])
 return f
def rnd(x):return int(1.5*x+.5)
def label(im,y,txt,size,color=white,x=360,b=0,bc=None):
 ft=font(rnd(size));parts=txt.split('|');w=[ft.getlength(p) for p in parts]
 xx=rnd(x)-sum(w)/2;d=ImageDraw.Draw(im)
 for j,(part,l) in enumerate(zip(parts,w)):
  col=gold if j%2 else color
  if part:d.text((xx,rnd(y)),part,font=ft,anchor='lm',fill=col,stroke_width=rnd(b),stroke_fill=bc or col)
  xx+=l
def box(im,rect,r,col):
 x,y,a,b=map(rnd,rect)
 sh=Image.new('RGBA',im.size);ImageDraw.Draw(sh).rounded_rectangle((x,y+6,a,b+6),rnd(r),(0,0,0,95))
 im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7.5)))
 ImageDraw.Draw(im).rounded_rectangle((x,y,a,b),rnd(r),col)
def merge(im):
 a=np.array(im);alpha=a[:,:,3:4]/255
 return (a[:,:,2::-1]*alpha).round().astype('uint8'),np.repeat(255-a[:,:,3:4],3,axis=2)
@lru_cache(36)
def caption(txt,priority):
 im=Image.new('RGBA',(W,410));sz=52 if priority else 49
 tw=font(rnd(sz)).getlength(txt.replace('|',''))
 assert tw<=861,(txt,tw,'split into two cues')
 half=max(228,int(tw/3+34))
 box(im,(360-half,115,360+half,212),22,dark)
 label(im,159,txt,sz,b=1)
 label(im,237,'억배 살림템',24,b=2,bc=(24,20,16,180))
 return merge(im)
@lru_cache(1)
def ad():
 im=Image.new('RGBA',(W,160))
 label(im,65,'[광고]',26,(255,255,255,211),x=634,b=2,bc=(31,27,26,112))
 return merge(im)
@lru_cache(4)
def lower(number):
 im=Image.new('RGBA',(W,220))
 box(im,(194,32,526,111),19,gold)
 label(im,67,'프로필 %d번'%number,42,dark,b=1)
 return merge(im)
def stamp(dst,pair):
 fg,inv=pair
 cv2.multiply(dst,inv,dst,scale=1/255)
 cv2.add(dst,fg,dst)
def overlay(frame,number,text,opening=False,closing=False):
 stamp(frame[:160],ad())
 stamp(frame[1075:1485],caption(text,opening or closing))
 if closing:stamp(frame[1425:1645],lower(number))
