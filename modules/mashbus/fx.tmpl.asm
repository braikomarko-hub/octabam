; ---- the six's F stage, one channel ({C}): T = F(S), S at $7d5c, T in a on return -------------
; gen.py writes it twice, L with its states at $7df0.., R at $7df8..; it uses a, x0, x1, y0, y1
; and the stage's value at $7d5e; b (the channel's result) is kept
msb_fx{c}:
        move    x:>$7d5b,a              ; CRUSH: one sample in N, its top bits
        tst     a
        beq     {p}01
        move    x:>$7def,a              ; this sample is taken
        tst     a
        beq     {p}02
        move    x:>$7d5c,a
        move    x:>$7ded,x0
        and     x0,a
        move    a1,x:>{S6}
{p}02:
        move    x:>{S6},a
        bra     {p}03
{p}01:
        move    x:>$7d5c,a
{p}03:
        asr     #$3,a,a                 ; an eighth: the resonances' headroom (LP's states reach 4.8 near 16 kHz)
        move    a,x:>$7d5e
        ; LP DOWN and HP BUILD: each a 2-pole state variable filter (the topology-preserving form,
        ; 12 dB/oct, its resonance from the ColdFire's a1..a3); its states ic1, ic2; v1..v3 in
        ; $7d5d, $7df7, $7dff
        move    x:>$7d58,a
        tst     a
        beq     {p}04
        move    x:>$7d5e,a              ; v3 = in - ic2
        move    x:>{S1},x0
        sub     x0,a
        move    a,x:>$7dff
        clr     a                       ; v1 = a1 ic1 + a2 v3
        move    x:>{S0},x0
        move    x:>$7de8,y0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d47,y0
        mac     y0,x0,a
        move    a,x:>$7d5d
        move    x:>{S1},a              ; v2 = ic2 + a2 ic1 + a3 v3
        move    x:>{S0},x0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d48,y0
        mac     y0,x0,a
        move    a,x:>$7df7
        asl     #$1,a,a                 ; ic2 = 2 v2 - ic2
        move    x:>{S1},x0
        sub     x0,a
        move    a,x:>{S1}
        move    x:>$7d5d,a              ; ic1 = 2 v1 - ic1
        asl     #$1,a,a
        move    x:>{S0},x0
        sub     x0,a
        move    a,x:>{S0}
        move    x:>$7df7,x0             ; low = v2
        move    x0,x:>$7d5e
{p}04:
        move    x:>$7d59,a
        tst     a
        beq     {p}05
        move    x:>$7d5e,a              ; v3 = in - ic2
        move    x:>{S3},x0
        sub     x0,a
        move    a,x:>$7dff
        clr     a                       ; v1 = a1 ic1 + a2 v3
        move    x:>{S2},x0
        move    x:>$7de9,y0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d4c,y0
        mac     y0,x0,a
        move    a,x:>$7d5d
        move    x:>{S3},a              ; v2 = ic2 + a2 ic1 + a3 v3
        move    x:>{S2},x0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d4f,y0
        mac     y0,x0,a
        move    a,x:>$7df7
        asl     #$1,a,a                 ; ic2 = 2 v2 - ic2
        move    x:>{S3},x0
        sub     x0,a
        move    a,x:>{S3}
        move    x:>$7d5d,a              ; ic1 = 2 v1 - ic1
        asl     #$1,a,a
        move    x:>{S2},x0
        sub     x0,a
        move    a,x:>{S2}
        move    x:>$7d5e,a              ; high = in - k v1 - v2
        move    x:>$7df7,x0
        sub     x0,a
        move    x:>$7d5d,x0
        move    x:>$7de7,y0
        mac     y0,x0,a
        mac     y0,x0,a
        move    a,x:>$7d5e
{p}05:
        move    x:>$7d5a,a              ; WAH: Chamberlin's state variable filter, its band
        tst     a
        beq     {p}06
        move    x:>{S5},x0              ; low += f band
        move    x:>$7dea,y0
        move    x:>{S4},a
        mac     y0,x0,a
        move    a,x:>{S4}
        move    a,x0
        move    x:>$7d5e,a              ; high = in - low - q band
        sub     x0,a
        move    x:>{S5},x0
        move    x:>$7deb,y0
        mac     y0,x0,a
        mac     y0,x0,a
        move    a,x0
        move    x:>$7dea,y0             ; band += f high
        move    x:>{S5},a
        mac     y0,x0,a
        move    a,x:>{S5}
        asr     #$1,a,a                 ; half the band: its peak 1.25
        move    a,x:>$7d5e
{p}06:
        move    x:>$7d5e,x0             ; GATE's gain (1 while GATE is off), the eighth back
        move    x:>$7de2,y0
        clr     a
        mac     y0,x0,a
        asl     #$3,a,a
        rts
