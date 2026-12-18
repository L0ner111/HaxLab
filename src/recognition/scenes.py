import cv2
import numpy as np
from src.recognition.bench import candidates
from src.recognition.loading import highlighted_title


def scene(frame,allow_pool=True,allow_loading=True):
    slots,team,player=candidates(frame) if allow_pool else ((),(),-1)
    if len(set(team)-{None})>=2 and (any(slots) or player>=0):
        return 'pool',(slots,team,player)
    h,w=frame.shape[:2]
    if abs(w/h-16/9)>.04:
        return None
    small=cv2.resize(frame,(960,540))
    for xs in ((205,388,572,756),(302,480,658),(283,480,677)):
        for y in (222,216,210):
            titles=[]
            for x in xs:
                band=small[y-7:y+7,x-58:x+58]
                mask=cv2.inRange(band,(130,160,160),(255,255,255))
                if np.count_nonzero(mask[:,40:76])<15 or np.mean(band)>115:
                    break
                titles.append(mask)
            else:
                # Blue button below the options, separate from title text.
                if any(np.mean(small[k:k+16,446:514,0].astype(float)-small[k:k+16,446:514,2])>55 for k in (420,435)):
                    return 'cards',(xs,tuple(titles))
    title=highlighted_title(frame) if allow_loading else None
    if title is not None:
        return 'loading',cv2.resize(title,(200,20))
    return None


class Gate:
    def __init__(self):
        self.last=None
        self.pending=None
        self.misses=0

    @staticmethod
    def same(a,b):
        if a and b and a[0]==b[0]=='pool':
            return a[1]==b[1]
        if a and b and a[0]==b[0]=='cards':
            return a[1][0]==b[1][0] and all(same_title(x,y) for x,y in zip(a[1][1],b[1][1]))
        return a and b and a[0]==b[0] and a[1].shape==b[1].shape and cv2.absdiff(a[1],b[1]).mean()<5

    def accept(self,item):
        if not item:
            self.pending=None
            self.misses+=1
            if self.misses>=2:
                self.last=None
            return False
        self.misses=0
        if self.same(item,self.last):
            self.pending=None
            return False
        if not self.same(item,self.pending):
            self.pending=item
            return False
        self.last=item
        self.pending=None
        return True


def pool_names(frame):
    slots,team,player=candidates(frame)
    if sum(cid is not None for cid in team)<2:
        raise ValueError('未识别到选人界面，请导入完整截图')
    return {'available':slots,'selected':team,'player':player}


def same_title(a,b):
    return cv2.absdiff(a,b).mean()<5
