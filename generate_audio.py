"""Rebuild original Starfall audio using only Python's standard library.

No sampled recordings, external compositions, downloads or runtime synthesis.
Run manually from the project directory; normal play uses bundled WAV files.
"""
from array import array
import math
from pathlib import Path
import random
import sys
import wave

RATE = 22050
TAU = math.tau
OUT = Path(__file__).resolve().parent / 'assets' / 'audio'


def write(name, duration, sample, peak=.45):
    values = [sample(i/RATE) for i in range(round(duration*RATE))]
    top = max(abs(v) for pair in values for v in pair) or 1
    data = array('h', (round(v/top*peak*32767) for pair in values for v in pair))
    if sys.byteorder != 'little': data.byteswap()
    with wave.open(str(OUT/(name+'.wav')), 'wb') as wav:
        wav.setparams((2,2,RATE,0,'NONE','not compressed'))
        wav.writeframes(data.tobytes())


def score(name, chords, pulse=False, dark=False):
    duration=12.0
    def sample(t):
        chord=chords[int(t/3)%4];local=t%3
        swell=math.sin(math.pi*local/3)**2
        # Integer cycles across the loop keep drone and modulation seams continuous.
        drone=.14*math.sin(TAU*55*t)+.055*math.sin(TAU*82.5*t)
        left=right=drone
        for i,midi in enumerate(chord):
            hz=440*2**((midi-69)/12)
            tone=swell*(.17*math.sin(TAU*hz*t)+.04*math.sin(TAU*hz*2*t))
            left+=tone*(.7 if i%2 else 1)
            right+=tone*(1 if i%2 else .7)
        if pulse:
            beat=t%.5;env=math.exp(-beat*(15 if dark else 9))*min(1,beat/.012)
            bass=.24*env*math.sin(TAU*(55 if dark else 110)*t)
            tick=.025*math.exp(-beat*50)*math.sin(TAU*880*t)
            left+=bass+tick;right+=bass+tick
        return left,right
    write(name,duration,sample,peak=.38)


def loop(name, base, gritty=0):
    def sample(t):
        slow=.8+.2*math.sin(TAU*.5*t)
        tone=slow*(math.sin(TAU*base*t)+.3*math.sin(TAU*(base*2)*t))
        texture=gritty*math.sin(TAU*620*t)*math.sin(TAU*3*t)
        return tone+texture, tone-texture*.4
    write(name,4,sample,peak=.30)


def effect(name,duration,start,end,noise=0,steps=None):
    rng=random.Random(name)
    def sample(t):
        x=t/duration
        env=min(1,t/.012)*(1-x)**2
        phase=TAU*(start*t+(end-start)*t*t/(2*duration))
        if steps:
            hz=steps[min(len(steps)-1,int(x*len(steps)))];phase=TAU*hz*t
            env*=min(1,(x*len(steps)%1)*10)
        v=env*(math.sin(phase)+.22*math.sin(phase*2)+noise*rng.uniform(-1,1))
        return v,v
    write(name,duration,sample,peak=.48)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    score('music_explore',[(50,57,64),(48,55,62),(53,60,67),(50,57,62)])
    score('music_station',[(50,57,66),(55,62,69),(52,59,66),(57,64,69)])
    score('music_combat',[(38,50,57),(36,48,55),(41,53,60),(38,50,57)],pulse=True)
    score('music_boss',[(26,38,45),(25,37,44),(29,41,48),(26,38,45)],pulse=True,dark=True)
    for name,base,grit in [('ambient_space',44,.03),('ambient_station',60,.08),
                           ('ambient_nebula',38,.15),('ambient_signal',72,.25),
                           ('engine',88,.12),('mining',132,.42),('salvage',96,.7)]:loop(name,base,grit)
    specs=[('laser',.16,1200,260,.1),('cannon',.22,170,40,.7),('missile',.40,120,300,.7),
           ('plasma',.28,470,85,.12),('railgun',.25,1600,80,.3),('void',.42,780,60,.12),
           ('shield_hit',.18,640,150,.22),('hull_hit',.18,145,55,.8),('impact',.13,320,65,.45),
           ('explosion',.85,85,24,1.2),('scan',.85,480,1500,.02),('jump',1.35,65,1500,.15),
           ('boost',.35,100,440,.2),('dock',.7,300,90,.05),('pickup',.18,600,1050,0),
           ('cycle',.25,260,640,.1),('ui',.07,580,720,0),('alarm',.55,380,380,.02),
           ('boss_charge',.9,110,780,.08)]
    for name,duration,start,end,noise in specs:effect(name,duration,start,end,noise)
    effect('reward',1.0,0,0,steps=[440,550,660,880])
    print(f'Generated {len(list(OUT.glob("*.wav")))} original stereo WAV files at {RATE} Hz.')


if __name__=='__main__':main()
