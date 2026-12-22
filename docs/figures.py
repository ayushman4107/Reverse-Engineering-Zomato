"""Draw the two static research figures. Requires Pillow and Calibri on Windows."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from functools import lru_cache

root=Path(__file__).resolve().parent/'images'
green='#114e43'
ink='#132e36'
muted='#39545a'
orange='#9d421f'
paper='#f7f7ef'
@lru_cache(None)
def font(n,bold):
    return ImageFont.truetype('calibrib.ttf' if bold else 'calibri.ttf',n)
def label(x,y,s,size=44,color=ink,bold=False,center=False):
    f=font(size,bold)
    width=d.textlength(s,font=f)
    assert (width/2 if center else width)+x<1800,s
    d.text((x,y),s,font=f,fill=color,anchor='mm' if center else 'lm')
def card(x,y,w,h,title,subtitle,fill,fg):
    d.rounded_rectangle((x,y,x+w,y+h),20,fill)
    label(x+w/2,y+h/2-29,title,50,fg,True,True)
    label(x+w/2,y+h/2+31,subtitle,39,fg,False,True)
def arrow(x,y,yy):
    d.line((x,y,x,yy),green,7)
    for a,b in [(y,16),(yy,-16)]:
        d.polygon([(x,a),(x-13,a+b),(x+13,a+b)],green)
im=Image.new('RGB',(1800,715),paper)
d=ImageDraw.Draw(im)
for i,(role,action) in enumerate([('Customer','Order and track'),('Kitchen','Accept and prepare'),('Rider','Collect and deliver')]):
    x=38+584*i
    card(x,30,555,156,role+'  /  '+str(8711+i),action,'#d6e9df',green)
    arrow(x+278,197,266)
card(38,277,1723,153,'Python service','Checks permissions, assigns riders and sends order updates',green,'white')
for i,(name,action) in enumerate([('PostgreSQL','Orders, stock and payments'),('Redis','Temporary menu copies')]):
    x=38+i*880
    arrow(x+421,441,512)
    card(x,523,843,157,name,action,'#f5ddbf',ink)
im.save(root/'architecture.png')
im=Image.new('RGB',(1800,1110),paper)
d=ImageDraw.Draw(im)
label(70,80,'One rider, two orders, one kitchen',74,green,True)
label(73,174,'A was ordered first and needs 20 more minutes. B is packed now.',48)
x=lambda minute:round(80+minute*40)
for t in [0,10,20,30,40]:
    d.line((x(t),302,x(t),820),'#bed0c9',3)
    label(x(t),263,str(t),39,muted,True,True)
label(140,263,'minutes',38,muted)
d.line((x(20),295,x(20),818),orange,5)
label(x(20)+22,318,'A ready',39,orange,True)
def bar(y,start,end,word,col,fg):
    d.rectangle((x(start),y,x(end)-3,y+102),col)
    assert d.textlength(word,font=font(38,True))<x(end)-x(start)-6
    label((x(start)+x(end))/2,y+50,word,38,fg,True,True)
def trip(y,start,dish,travel):
    end=start+2.5+travel
    bar(y,start,end,'Deliver '+dish,green if dish=='A' else '#98451f','white')
    return end
label(80,346,'Oldest first',49,ink,True)
bar(398,0,20,'Wait at the kitchen','#dae3de',ink)
a=trip(398,20,'A',6)
bar(398,a,a+6,'Return','#f1d7b0',ink)
b=trip(398,a+6,'B',4)
label(80,551,'A delivered at 28½ min',40,green,True)
label(1190,551,'B delivered at 41 min',40,orange,True)
label(80,644,'Protected return',49,ink,True)
b2=trip(700,0,'B',4)
bar(700,b2,b2+4,'Return','#f1d7b0',ink)
bar(700,b2+4,20,'Wait','#dae3de',ink)
assert trip(700,20,'A',6)==a and b-b2==34.5
label(80,853,'B delivered at 6½ min',40,orange,True)
label(884,853,'A delivered at 28½ min',40,green,True)
label(74,946,'B arrives 34½ minutes earlier. A arrives at the same time.',54,green,True)
label(75,1034,'Illustrative trip. Each delivery includes 90 seconds for pickup and 60 for handover.',39,muted)
im.save(root/'dispatch-comparison.png')
