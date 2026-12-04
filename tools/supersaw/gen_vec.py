"""vectors for ssawhost: per frame int32 track, int32 words[84], int32 expected[16]"""
import random, struct, sys
import ssaw_int as S
random.seed(303)
V = [S.Voice() for _ in range(4)]
out = open(sys.argv[1], 'wb'); nfr = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
cur = [None] * 4; n = 0
while n < nfr:
    t = random.randrange(4)
    if cur[t] is None or random.random() < 0.02:               # a new note or chord, new knobs
        k = random.choice([1, 1, 2, 3])
        root = random.randrange(24, 96)
        notes = [root + i for i in sorted(random.sample(range(0, 13), k))]
        cur[t] = (notes, random.randrange(128), random.randrange(128))
        new = 1 if random.random() < 0.3 else 0
    else: new = 0
    if random.random() < 0.001: cur[t] = ([24], 127, 127)       # corners
    if random.random() < 0.001: cur[t] = ([108, 115, 120], 127, 127)
    w = S.control(*cur[t], new=new)
    exp = V[t].frame(w)
    out.write(struct.pack('<i84i16i', t, *w, *[S.s24(v) for v in exp])); n += 1
print('frames', n)
