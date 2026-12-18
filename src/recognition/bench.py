from pathlib import Path
from functools import lru_cache
import cv2
import numpy as np

def feature(tile):
    v = cv2.resize(tile, (10, 10), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()
    v -= v.mean()
    return v / max(1., np.linalg.norm(v))


@lru_cache(maxsize=1)
def references():
    with np.load(Path(__file__).resolve().parents[2] / 'assets/bench.npz') as archive:
        return archive['ids'], archive['vectors']


def match(tile, size, offsets):
    ids, vectors = references()
    views = np.stack([feature(tile[y:y+size, x:x+size]) for y in offsets for x in offsets])
    scores = np.einsum('ij,kj->ik', vectors, views).max(axis=1)
    second, best = scores.argsort()[-2:]
    if scores[best] >= .81 and scores[best]-scores[second] >= .08:
        return str(ids[best])


def candidates(frame):
    h,w=frame.shape[:2]
    if w<640 or abs(w/h-16/9)>.07:
        return (),(),-1
    strip=cv2.resize(frame[:round(80*w/1480)],(1480,80),interpolation=cv2.INTER_AREA)
    slots=[]
    for x in range(435,1115,68):
        tile=strip[6:70,x-32:x+32]
        if cv2.cvtColor(tile[12:49,12:52],cv2.COLOR_BGR2GRAY).std()>=15:
            slots.append(match(tile,48,range(4,14,2)))
    side=cv2.resize(frame[:round(580*w/1480),:round(245*w/1480)],(245,580))
    team=[]
    yellow=[]
    for y in range(152,524,92):
        tile=side[y-38:y+42,58:138]
        ids,vectors=references()
        views=np.stack([feature(tile[j:j+m,i:i+m]) for m in (54,58,62,66)
                        for j in range(40-m//2-4,40-m//2+5,2)
                        for i in range(40-m//2-4,40-m//2+5,2)])
        scores=(vectors@views.T).max(axis=1)
        second,best=scores.argsort()[-2:]
        team.append(str(ids[best]) if scores[best]>=.68 and scores[best]-scores[second]>=.08 else None)
        yellow.append(cv2.countNonZero(cv2.inRange(side[y-25:y+19,145:240],(0,125,175),(100,255,255))))
    return tuple(slots),tuple(team),int(np.argmax(yellow)) if max(yellow)>80 else -1

