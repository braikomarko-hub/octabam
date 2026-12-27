; ---- the filters' F stage, one channel ({C}): T = F(S), S at $7d5c, T in a on return ----------
; gen.py writes it twice, L with its states at $7df0.., R at $7df8..; it uses a, x0, x1, y0, y1;
; b (the channel's result) is kept. Every cycle here is core 0's, 32 times a frame, so what can stay in
; a register does.
; LP DOWN and HP BUILD: each a 2-pole state variable filter (the topology-preserving form, 12 dB/oct,
; its resonance from the ColdFire's a1..a3), its states ic1, ic2. v3 = in - ic2; v1 = a1 ic1 + a2 v3;
; v2 = ic2 + a2 ic1 + a3 v3; ic1 = 2 v1 - ic1; ic2 = 2 v2 - ic2; low = v2, high = in - k v1 - v2
msb_fx{c}:
        move    #>$7dea,r5              ; LP's a1, a2, a3, then HP's
        move    #>{S1},r0
        move    x:>$7d58,a
        tst     a
        beq     {p}04
        move    x:>$7d5c,a
        asr     #$3,a,a                 ; an eighth: the resonances' headroom (LP's states reach 4.8 near 16 kHz)
        move    x:(r0),x0              ; ic2
        move    (r0)-
        sub     x0,a
        move    a,x1                    ; v3
        move    x:(r0),x0               ; ic1
        clr     a
        move    x:(r5)+,y0              ; a1
        mac     y0,x0,a
        move    x:(r5)+,y0              ; a2
        mac     x1,y0,a                 ; v1
        asl     #$1,a,a
        sub     x0,a
        move    a,x:(r0)+
        move    x:(r0),a
        mac     y0,x0,a
        move    x:(r5)+,y0              ; a3
        mac     x1,y0,a                 ; v2: low
        move    a,y1
        asl     #$1,a,a
        move    x:(r0),x0
        sub     x0,a
        move    a,x:(r0)
        move    x:>$7d59,a              ; HP BUILD after it
        tst     a
        bne     {p}05
        move    y1,a                    ; the eighth back
        asl     #$3,a,a
        rts
{p}04:
        move    #>$7ded,r5
        move    x:>$7d5c,a              ; HP BUILD alone (or neither: a frame of the ramp)
        asr     #$3,a,a
        move    a,y1
        move    x:>$7d59,a
        tst     a
        beq     {p}06
{p}05:
        move    #>{S3},r0
        move    y1,a
        nop
        move    x:(r0),x0
        move    (r0)-
        sub     x0,a
        move    a,x1                    ; v3
        move    x:(r0),x0
        clr     a
        move    x:(r5)+,y0
        mac     y0,x0,a
        move    x:(r5)+,y0
        mac     x1,y0,a                 ; v1
        move    a,x:>$7d5d
        asl     #$1,a,a
        sub     x0,a
        move    a,x:(r0)+
        move    x:(r0),a
        mac     y0,x0,a
        move    x:(r5)+,y0
        mac     x1,y0,a                 ; v2
        move    a,x1
        asl     #$1,a,a
        move    x:(r0),x0
        sub     x0,a
        move    a,x:(r0)
        move    y1,a                    ; high
        sub     x1,a
        move    x:>$7d5d,x0
        move    x:>$7de7,y0
        mac     y0,x0,a
        mac     y0,x0,a
        asl     #$3,a,a                 ; the eighth back
        rts
{p}06:
        move    x:>$7d5c,a
        rts
