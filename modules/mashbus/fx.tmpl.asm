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
        asr     #$2,a,a                 ; a quarter: the resonance's headroom
        move    a,x:>$7d5e
        move    x:>$7d58,a              ; LP DOWN: two one-poles, s += a (x - s)
        tst     a
        beq     {p}04
        move    x:>$7d5e,a
        move    x:>{S0},x0
        sub     x0,a
        move    a,x0
        move    x:>$7de8,y0
        move    x:>{S0},a
        mac     y0,x0,a
        move    a,x:>{S0}
        move    x:>{S1},x0
        sub     x0,a
        move    a,x0
        move    x:>{S1},a
        mac     y0,x0,a
        move    a,x:>{S1}
        move    a,x:>$7d5e
{p}04:
        move    x:>$7d59,a              ; HP BUILD: two one-pole high passes, x - s, s += a (x - s)
        tst     a
        beq     {p}05
        move    x:>$7d5e,a
        move    x:>{S2},x0
        sub     x0,a
        move    a,x0
        move    x:>$7de9,y0
        move    x:>{S2},a
        mac     y0,x0,a
        move    a,x:>{S2}
        move    a,x0
        move    x:>$7d5e,a
        sub     x0,a
        move    a,x:>$7d5e
        move    x:>{S3},x0
        sub     x0,a
        move    a,x0
        move    x:>{S3},a
        mac     y0,x0,a
        move    a,x:>{S3}
        move    a,x0
        move    x:>$7d5e,a
        sub     x0,a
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
        move    x:>$7d5e,x0             ; GATE's gain (1 while GATE is off), the quarter back
        move    x:>$7de2,y0
        clr     a
        mac     y0,x0,a
        asl     #$2,a,a
        rts
