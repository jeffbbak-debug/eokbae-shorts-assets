"""Full vertical footage and measured 1257 captions at 1080x1920."""
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import numpy as np,cv2,os
from functools import lru_cache
W,H=1080,1920
@lru_cache(None)
def font(px,weight='ExtraBold'):
 return ImageFont.truetype(os.path.join(os.path.dirname(__file__),f'Pretendard-{weight}.otf'),px)
def merge(im):
 a=np.asarray(im);alpha=a[:,:,3:4]/255
 return (a[:,:,2::-1]*alpha).round().astype('uint8'),np.repeat(255-a[:,:,3:4],3,axis=2)
def center(d,x,y,text,ft,fill):
 a,b,c,e=d.textbbox((0,0),text,font=ft)
 d.text((round(x-(a+c)/2),round(y-(b+e)/2)),text,font=ft,fill=fill)
@lru_cache(1)
def ad():
 im=Image.new('RGBA',(174,92));s=Image.new('RGBA',im.size)
 center(ImageDraw.Draw(s),86,47,'[광고]',font(37,'Bold'),(0,0,0,214))
 im.alpha_composite(s.filter(ImageFilter.GaussianBlur(3)))
 center(ImageDraw.Draw(im),86,44,'[광고]',font(37,'Bold'),(255,255,255,155))
 return merge(im)
@lru_cache(24)
def caption(txt):
 closing=txt.startswith('프로필 ')
 ft=font(66 if closing else 67)
 x=534;cy=83
 w=round(ft.getlength(txt))+76
 assert w<=970,(w,txt)
 h=111 if closing else 113
 a=x-w//2;b=cy-h//2;rect=(a,b,a+w-1,b+h-1)
 im=Image.new('RGBA',(W,213))
 sh=Image.new('RGBA',im.size);d=ImageDraw.Draw(sh)
 d.rounded_rectangle((a,b+7,a+w-1,b+7+h-1),22,fill=(0,0,0,105))
 im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
 d=ImageDraw.Draw(im)
 d.rounded_rectangle(rect,22,fill=(250,220,14,255) if closing else (255,255,255,232))
 black=(17,18,18,255)
 if closing:
  left,right=txt.split('번',1);left+='번'
  y=round(cy-sum(ft.getbbox(txt)[1::2])/2);pos=x-ft.getlength(txt)/2
  d.text((round(pos),y),left,font=ft,fill=(181,40,19,255))
  d.text((round(pos+ft.getlength(left)),y),right,font=ft,fill=black)
 else:center(d,x,cy,txt,ft,black)
 sh=Image.new('RGBA',im.size);d=ImageDraw.Draw(sh)
 center(d,x,171,'@eokbae_item',font(29,'Bold'),(0,0,0,255))
 im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2.6)))
 center(ImageDraw.Draw(im),x,169,'@eokbae_item',font(29,'Bold'),(255,255,255,206))
 return merge(im)
def stamp(dst,pair):
 fg,inv=pair
 cv2.multiply(dst,inv,dst,scale=1/255)
 cv2.add(dst,fg,dst)
def overlay(frame,text,y):
 stamp(frame[87:179,874:1048],ad())
 stamp(frame[y-83:y+130],caption(text))
def full(x,cx,top):
 h=x.shape[0]-top;w=round(h*9/16)
 l=int(np.clip(round(cx-w/2),0,x.shape[1]-w))
 crop=x[top:top+h,l:l+w]
 return cv2.resize(cv2.addWeighted(crop,1.40,cv2.GaussianBlur(crop,(5,5),1.0),-.39,-1),(1080,1920),interpolation=cv2.INTER_CUBIC)
