"""Incremental recognition for validated game card layouts only."""
import cv2
import numpy as np
from src.recognition.ocr import Hit,clean
from src.recognition.scenes import same_title


def title_crop(frame,centre):
    h,w=frame.shape[:2]
    x=round(centre*w/960)
    d=round(w*.066)
    top=int(.367*h)
    band=frame[top:int(.424*h),x-d:x+d,:3]
    mask=cv2.inRange(band,(130,160,160),(255,255,255))
    dense=mask[:,d-30:d+30].sum(1)
    y=int(np.argmax(np.convolve(dense,np.ones(round(h*.019)),'same')))
    b=round(h*.012)
    lo=max(0,y-b)
    l,_,width,_=cv2.boundingRect(mask[lo:y+b])
    crop=band[lo:y+b,max(0,l-3):l+width+3]
    return cv2.resize(crop,None,fx=2,fy=2),(top+y)/h


class LiveCards:
    def __init__(self):
        self.key=None
        self.hits=[]
        self.masks=()

    def read(self,rec,frame,catalog,layout):
        xs,masks=layout
        key=(frame.shape,xs)
        reuse=self.key==key and self.catalog is catalog
        hits=self.hits.copy() if reuse else [None]*len(xs)
        changed=[i for i,m in enumerate(masks) if not hits[i] or not same_title(m,self.masks[i])]
        if changed:
            crops,ys=zip(*(title_crop(frame,xs[i]) for i in changed))
            index={clean(name):aid for aid,(name,_) in catalog.items()}
            for i,result in zip(changed,rec.predict(list(crops)),strict=True):
                text=result['rec_text']
                score=float(result['rec_score'])
                name=clean(text)
                hits[i]=None
                if score>=.78 and len(name)>=2:
                    aid=index.get(name)
                    hits[i]=Hit(i,aid,*catalog.get(aid,(text,'未入库')),score)
            self.y=float(np.median(ys))
        self.key,self.catalog,self.masks,self.hits=key,catalog,masks,hits
        return hits,changed,self.y
