"""One portrait pitch scale for native tactical widgets and their hit tests."""
from dataclasses import dataclass

import zipper_theme as z

PITCH_WIDTH=68
PITCH_LENGTH=105
SHIRT=((-9,-6),(-4,-10),(-2,-7),(2,-7),(4,-10),(9,-6),(12,-2),
       (8,2),(5,0),(5,9),(-5,9),(-5,0),(-8,2),(-12,-2))


@dataclass(frozen=True)
class Field:
    x: float
    y: float
    width: float
    height: float

    def xy(self,nx,ny):
        return self.x+nx*self.width,self.y+ny*self.height

    def to_norm(self,x,y):
        return (x-self.x)/self.width,(y-self.y)/self.height


def fit(w,h):
    scale=min(max(1,w-24)/PITCH_WIDTH,max(1,h-20)/PITCH_LENGTH)
    ww,hh=PITCH_WIDTH*scale,PITCH_LENGTH*scale
    return Field((w-ww)/2,(h-hh)/2,ww,hh)


def paint(c,w,h):
    f=fit(w,h)
    c.create_rectangle(*f.xy(0,0),*f.xy(1,1),fill=z.PITCH,outline="")
    for i in range(0,8,2):
        c.create_rectangle(*f.xy(0,i/8),*f.xy(1,(i+1)/8),fill=z.GRASS,outline="")
    c.create_rectangle(*f.xy(0,0),*f.xy(1,1),outline=z.MARK,width=1,tags=("pitch-outline",))
    c.create_line(*f.xy(0,.5),*f.xy(1,.5),fill=z.MARK)
    cx,cy=f.xy(.5,.5)
    radius=f.width*9.15/PITCH_WIDTH
    c.create_oval(cx-radius,cy-radius,cx+radius,cy+radius,outline=z.MARK)
    for y,sgn in ((0,1),(1,-1)):
        line=lambda depth:y+sgn*depth/PITCH_LENGTH
        box=lambda width,depth: c.create_rectangle(*f.xy(.5-width/(2*PITCH_WIDTH),y),
                       *f.xy(.5+width/(2*PITCH_WIDTH),line(depth)),outline=z.MARK)
        box(40.32,16.5);box(18.32,5.5);box(7.32,1.8)
        x,yy=f.xy(.5,line(11));c.create_oval(x-1,yy-1,x+1,yy+1,fill=z.MARK,outline="")
    return f


def player(c,x,y,fill,tag,*,selected=False,scale=1.0,outline=None):
    if selected:
        c.create_oval(x-15*scale,y-15*scale,x+15*scale,y+15*scale,
                      outline="#f2bc78",width=2,tags=(tag,))
    c.create_polygon(*[v for px,py in SHIRT for v in (x+px*scale,y+py*scale)],
                     fill=fill,outline=outline or "",tags=(tag,))
