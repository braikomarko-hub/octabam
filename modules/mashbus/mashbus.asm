; ---------------------------------------------------------------------------
; MASHBUS -- the master bus of payload A (core 0): MASHUP and the six (LP DOWN,
; HP BUILD, WAH, GATE, ECO, CRUSH) on the tracks you choose, then MOCKTRON, on MAIN. Derived from Robbie's MASHUP and MOCKTRON
; (GPL-2.0-or-later).
;
; GENERATED (do not edit) from mashbus.tmpl.asm by gen.py, which writes the six's F stage
; (fx.tmpl.asm) twice, L and R, and appends MOCKTRON's own
; generated code (modules/mocktron/mocktron.asm) from its message on: its
; frame loop (the ring, MASHUP's blend) is replaced by msb_heavy's, its
; P:$2d5 replay dropped, its light's MASHUP repack dropped. Edit the template.
;
; THE BUS RUNS ONE FRAME LATE (16 samples, 0.36 ms), always, in three parts:
;   msb_main, P:$2d5 (`move x:>$206,r0`, replayed): core 0 has just mixed the
;     frame's 16 samples into the ring half at x:$203 (8 words a sample: cue
;     L, cue R, MAIN L, MAIN R, ...). Each MAIN pair is taken out and the
;     previous frame's result put in its place; while MASHUP plays, the
;     frame's MAIN gains are copied too (the cue mix reuses Y:$40..$5f). Short,
;     so the recorders' pack and the cue mix that follow are where stock has
;     them, within the time ESAI's DMA leaves.
;   msb_heavy, P:$35d (`move x:>$207,r0`, replayed): after the cue mix, the
;     frame taken out goes through MASHUP, then each sample through MOCKTRON's
;     chain (mk_chQ, L with Y:$c00, R with Y:$c40), into the result the next
;     frame's msb_main puts in; then MOCKTRON's message (mk_msgQ).
;   mk_pubQ, P:$2ee (`move x:>$203,r1`, replayed): SAFETY's light into MAIN's
;     read-back, as MOCKTRON sends it.
; MAIN, its read-back (the recorders, USB) and the cue's MAIN share are one
; frame behind the mixdown, with MASHUP idle too.
;
; The ColdFire's block, at this frame's bank + $320 (x:$207 + $320), one
; halfword a word (the host port's high byte is stale):
;   hw 0       g, MASHUP's share at the frame's end, 0..$7fff ($7fff = 1)
;   hw 1..32   MASHUP's 16 x (L, R), each a sample's top 16 bits
;   hw 33      the tracks MASHUP replaces, bit k = track k + 1
;   hw 50..81  ECO's wet sound, 16 x (L, R), added to MAIN as it is
;   hw 82      h, the F stage's share at the frame's end, 0..$7fff
;   hw 83      the flags: bit 0 LP DOWN, 1 HP BUILD, 2 WAH, 3 CRUSH, 4 ECO, 5 GATE
;   hw 84, 85  LP DOWN's and HP BUILD's a1 (Q15; the state variable filters, fx.tmpl.asm)
;   hw 86, 87  WAH's f and -q/2 (Q15, signed)
;   hw 88      GATE's gain at the frame's end, 0..$7fff
;   hw 89, 90  CRUSH's hold (samples) and its mask (the top 16 bits)
;   hw 91, 92  LP DOWN's a2, a3   hw 93, 94  HP BUILD's a2, a3   hw 95  HP BUILD's -k/2 (signed)
;   hw 49      $4d42 ('MB'): the block is the ColdFire's; anything else,
;              MASHUP is idle (SRAM as the boot left it)
; MOCKTRON's settings come as MOCKTRON's do: halfwords $37..$3f of the level
; page (x:$205), from the frame builder (mk_fw).
;
; MASHUP: out = live + g (M - B), B the chosen tracks' share of MAIN,
; formed as the mixdown forms MAIN (each track's mac with its MAIN gain,
; asl #2, the move's limit), so live - B holds the other tracks and the
; inputs exactly. MASTER TRACK (MAIN is track 8 alone): the ColdFire plays
; no MASHUP; B would be MAIN itself, and is.
;
; The six: S = B + g (M - B), what the chosen tracks play now; T = F(S), CRUSH,
; an eighth, LP DOWN, HP BUILD, WAH, GATE's gain, eight times (fx.tmpl.asm);
; out = live + g (M - B) + h (T - S) + ECO. h and GATE's gain move a step a
; sample from their values at the frame's start to the block's; a filter's
; states are cleared while it is off.
;
; Registers. Free at P:$2d5: r0 n0 r1 n1 and the data ALU; m0 is $ffffff
; (P:$2d3). Used at P:$2d5 or P:$35d and not kept: r2 r3 r4 r5 r7 n3 n4 n7;
; at P:$35d also r0 r1 n0 (the replay loads r0, P:$35f r1). Stock writes each
; before it reads it again, on both paths (r2 P:$385; r3 P:$3a5 or $421; r4
; P:$2f2 and $36c; r5 P:$3b1 or $5ce; r7 P:$3ae or $426; n3 P:$48a; n4 P:$3b7
; or $490; n7 P:$42a; n0 where its users set it); OCTA303 SEAM's hook at
; P:$39c writes its own. r6, m0 and m6 are not touched. At P:$2ee, MOCKTRON's
; own: the data ALU, r1, n1, r0 (reloaded as stock left it); r7 kept in n1.
; Every instruction form here has a stock site or a register row
; (tools/build/dsp_forms.py); MOCKTRON's are its own.
;
; X:$7d00..$7dff (stock's unreferenced X:$7a92..$7fff, no DMA in its 8K
; block; OCTA303 SEAM's X:$7c00..$7cff below):
;   $7d00..$7d1f  the frame taken out (L, R)  $7d20..$7d3f  the result to put in
;   $7d40 magic   $7d41 g   $7d42 g's step   $7d43 the tracks' sample pointer
;   $7d44 the gains' pointer   $7d45 the MASHUP sample pointer
;   $7d46 1 when msb_main copied this frame's gains   $7d49 the mask   $7d4b g at the end
;   $7d47, $7d48  LP's a2, a3   $7d4c, $7d4f  HP's a2, a3   $7de7  HP's -k/2
;   $7d5d, $7df7, $7dff  the filters' v1, v2, v3   $7d4a h at either end (0: no F stage)   $7d4d ECO's pointer
;   $7d4e ECO's share ($7fffff or 0)
;   $7d50..$7d57  the mask a track a word (0: not chosen)   $7d5f a scratch word
;   $7d58..$7d5b  LP DOWN, HP BUILD, WAH, CRUSH on (0: off)   $7d5c S   $7d5e the F stage's value
;   $7d60..$7ddf  the frame's MAIN gains, 16 x 8 (copied while MASHUP or the F stage plays)
;   $7de0 h   $7de1 h's step   $7de2 GATE's gain   $7de3 its step   $7de4 h at the end
;   $7de5 GATE's gain at the end   $7de6 the flags   $7de8 LP's a1   $7de9 HP's a1
;   $7dea WAH's f   $7deb WAH's -q/2   $7dec CRUSH's hold   $7ded its mask
;   $7dee CRUSH's count   $7def 1 when this sample is CRUSH's
;   $7df0..$7df6  L's states: LP ic1, ic2, HP ic1, ic2, WAH low, band, CRUSH's sample; R's at $7df8
; Y:$c00..$c7f   MOCKTRON's two channel blocks (L $c00, R $c40), as MOCKTRON
; Y:$c22..$c29   a sample's chosen tracks' gains, the others 0: words of L's
;                block MOCKTRON never reads or writes (its init clears them)
; ---------------------------------------------------------------------------

msb_main:
; ---- once after a boot: no previous frame, nothing on ------------------------------
        move    x:>$7d40,a
        move    #>$4d4253,x0
        cmp     x0,a
        beq     msb_go
        clr     a
        move    #>$7d20,r1
        nop
        nop
        do      #<$20,>msb_z
        move    a,x:(r1)+
msb_z:
        move    #>$7de0,r1
        nop
        nop
        do      #<$20,>msb_iz
        move    a,x:(r1)+
msb_iz:
        move    a,x:>$7d58
        move    a,x:>$7d59
        move    a,x:>$7d5a
        move    a,x:>$7d5b
        move    a,x:>$7d41
        move    #>$4d4253,x0
        move    x0,x:>$7d40
msb_go:
; ---- each MAIN pair out, the previous frame's result in ------------------------------
        move    x:>$203,a
        add     #>$000002,a             ; MAIN L of sample 0
        move    a,r3
        move    #>$7d00,r0
        move    #>$7d20,r1
        move    #$7,n3
        nop
        do      #<$10,>msb_swap
        move    x:(r3)+,x0              ; live L
        move    x0,x:(r0)+
        move    x:(r3),x0               ; live R
        move    x0,x:(r0)+
        move    x:(r1)+,x0              ; the result's L
        move    x0,x:>$7d5f
        move    x:(r1)+,x0              ; and R
        move    x0,x:(r3)
        move    (r3)-
        move    x:>$7d5f,x0
        move    x0,x:(r3)+
        move    (r3)+n3                 ; the next sample's L
msb_swap:
; ---- MASHUP this frame (g at its start, or the block's g at its end): the frame's MAIN gains,
; before the cue mix reuses Y:$40..; $7d46 tells msb_heavy whether they were copied
        clr     a
        move    a,x:>$7d46
        move    x:>$7d41,x0             ; g or h at the frame's start
        move    x:>$7de0,a
        or      x0,a
        move    a1,x0
        move    x0,a
        tst     a
        bne     msb_cg
        move    x:>$207,r7
        nop
        nop
        move    x:(r7+$351),a           ; hw 49: the block is the ColdFire's
        and     #>$00ffff,a
        move    a1,x0
        move    x0,a
        move    #>$004d42,x0
        cmp     x0,a
        bne     msb_out
        move    x:(r7+$320),a           ; hw 0, g at the end
        and     #>$00ffff,a
        move    a1,x0
        move    x:(r7+$372),a           ; hw 82, h at the end
        and     #>$00ffff,a
        or      x0,a
        move    a1,x0
        move    x0,a
        tst     a
        beq     msb_out
msb_cg:
        move    #>$000001,x0
        move    x0,x:>$7d46
        move    #>$4a,r4
        move    #>$7d60,r5
        move    #$c,n4
        nop
        do      #<$10,>msb_gc
        do      #<$8,>msb_gr
        move    y:(r4)+,x0
        move    x0,x:(r5)+
msb_gr:
        move    (r4)+n4                 ; the next sample's: 20 words on
msb_gc:
msb_out:
        move    x:>$206,r0              ; --- displaced ---
        rts

; ===========================================================================
; P:$35d, after the cue mix: the frame taken out through the bus
; ===========================================================================
msb_heavy:
; ---- the block (r7 = this frame's bank, the block at +$320); hw 49 'MB' or idle ----
        clr     a
        move    a,x:>$7d4b              ; g's end: 0 unless the block says
        move    a,x:>$7de4              ; h's end and the flags: the same
        move    a,x:>$7de6
        move    #>$7fffff,x0            ; GATE's gain: 1
        move    x0,x:>$7de5
        move    x:>$207,r7
        nop
        nop
        move    x:(r7+$351),a
        and     #>$00ffff,a
        move    a1,x0
        move    x0,a
        move    #>$004d42,x0
        cmp     x0,a
        bne     msb_dec
        move    x:(r7+$320),a           ; hw 0, g
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x0
        move    x0,a
        move    #>$7fff00,x0
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a                    ; $7fff is 1: the chosen tracks go entirely
        move    a1,x:>$7d4b
        move    x:(r7+$341),a           ; hw 33, the mask
        and     #>$0000ff,a
        move    a1,x:>$7d49
        move    x:(r7+$372),a           ; hw 82, h
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x0
        move    x0,a
        move    #>$7fff00,x0
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a
        move    a1,x:>$7de4
        move    x:(r7+$378),a           ; hw 88, GATE's gain
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x0
        move    x0,a
        move    #>$7fff00,x0
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a
        move    a1,x:>$7de5
        move    x:(r7+$373),a           ; hw 83, the flags
        and     #>$00003f,a
        move    a1,x:>$7de6
        move    x:(r7+$374),a           ; hw 84..87: LP's a1, HP's a1, WAH's f, its -q/2
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7de8
        move    x:(r7+$375),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7de9
        move    x:(r7+$376),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7dea
        move    x:(r7+$377),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7deb
        move    x:(r7+$37b),a           ; hw 91..95: LP's a2, a3, HP's a2, a3, its -k/2
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7d47
        move    x:(r7+$37c),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7d48
        move    x:(r7+$37d),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7d4c
        move    x:(r7+$37e),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7d4f
        move    x:(r7+$37f),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7de7
        move    x:(r7+$379),a           ; hw 89, CRUSH's hold
        and     #>$00ffff,a
        move    a1,x:>$7dec
        move    x:(r7+$37a),a           ; hw 90, its mask
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,x:>$7ded
        move    x:>$7d46,a              ; the gains not copied (the block came after msb_main read
        tst     a                       ; it): MASHUP and the F stage wait a frame; ECO plays
        bne     msb_dec
        clr     a
        move    a,x:>$7d4b
        move    a,x:>$7de4
        move    x:>$7de6,a
        and     #>$000010,a
        move    a1,x:>$7de6
msb_dec:
; ---- the six this frame: each filter on or off, cleared while off; ECO's share; the steps --------
        move    x:>$7de6,a
        and     #>$000001,a
        move    a1,x0
        move    x:>$7d58,a              ; LP DOWN was on: its states go on
        move    x0,x:>$7d58
        tst     a
        bne     msb_k1
        clr     a
        move    a,x:>$7df0
        move    a,x:>$7df1
        move    a,x:>$7df8
        move    a,x:>$7df9
msb_k1:
        move    x:>$7de6,a
        and     #>$000002,a
        move    a1,x0
        move    x:>$7d59,a
        move    x0,x:>$7d59
        tst     a
        bne     msb_k2
        clr     a
        move    a,x:>$7df2
        move    a,x:>$7df3
        move    a,x:>$7dfa
        move    a,x:>$7dfb
msb_k2:
        move    x:>$7de6,a
        and     #>$000004,a
        move    a1,x0
        move    x:>$7d5a,a
        move    x0,x:>$7d5a
        tst     a
        bne     msb_k3
        clr     a
        move    a,x:>$7df4
        move    a,x:>$7df5
        move    a,x:>$7dfc
        move    a,x:>$7dfd
msb_k3:
        move    x:>$7de6,a
        and     #>$000008,a
        move    a1,x0
        move    x:>$7d5b,a              ; CRUSH comes on: its first sample is taken
        move    x0,x:>$7d5b
        tst     a
        bne     msb_k4
        clr     a
        move    a,x:>$7dee
msb_k4:
        move    x:>$7de6,a              ; ECO's share
        and     #>$000010,a
        move    a1,x0
        move    x0,a
        tst     a
        beq     msb_e0
        move    #>$7fffff,x0
        move    x0,a
msb_e0:
        move    a1,x:>$7d4e
        move    x:>$7de0,x0             ; h at either end: the F stage runs
        move    x:>$7de4,a
        or      x0,a
        move    a1,x:>$7d4a
        move    x:>$7de4,a              ; h's step a sample
        move    x:>$7de0,x0
        sub     x0,a
        asr     #$4,a,a
        move    a1,x:>$7de1
        move    x:>$7de5,a              ; GATE's gain's step
        move    x:>$7de2,x0
        sub     x0,a
        asr     #$4,a,a
        move    a1,x:>$7de3
; ---- MASHUP this frame: g at either end (msb_main copied the gains if it was last frame) --
        move    x:>$7d41,x0             ; MASHUP, the F stage or ECO
        move    x:>$7d4b,a
        or      x0,a
        move    x:>$7d4a,x0
        or      x0,a
        move    x:>$7d4e,x0
        or      x0,a
        move    a1,x0
        move    x0,a
        tst     a
        bne     msb_mash
        move    #>$7d00,r0              ; no MASHUP: the frame as it came
        move    #>$7d20,r1
        nop
        nop
        do      #<$20,>msb_cz
        move    x:(r0)+,x0
        move    x0,x:(r1)+
msb_cz:
        bra     msb_mtrn
; ---- MASHUP on each sample of the frame taken out -----------------------------------------
msb_mash:
        move    x:>$7d4b,a              ; g's step a sample: (end - start) / 16
        move    x:>$7d41,x0
        sub     x0,a
        asr     #$4,a,a
        move    a1,x:>$7d42
        move    x:>$7d49,a              ; the mask, a track a word
        and     #>$000001,a
        move    a1,x:>$7d50
        move    x:>$7d49,a
        and     #>$000002,a
        move    a1,x:>$7d51
        move    x:>$7d49,a
        and     #>$000004,a
        move    a1,x:>$7d52
        move    x:>$7d49,a
        and     #>$000008,a
        move    a1,x:>$7d53
        move    x:>$7d49,a
        and     #>$000010,a
        move    a1,x:>$7d54
        move    x:>$7d49,a
        and     #>$000020,a
        move    a1,x:>$7d55
        move    x:>$7d49,a
        and     #>$000040,a
        move    a1,x:>$7d56
        move    x:>$7d49,a
        and     #>$000080,a
        move    a1,x:>$7d57
        move    x:>$204,a               ; the forwarded blocks: track 1 L of sample 0
        move    a1,x:>$7d43
        move    #>$007d60,a             ; the copied gains of sample 0
        move    a1,x:>$7d44
        move    x:>$207,a
        add     #>$000321,a             ; hw 1, MASHUP's first sample
        move    a1,x:>$7d45
        move    x:>$207,a
        add     #>$000352,a             ; hw 50, ECO's first sample
        move    a1,x:>$7d4d
        move    #>$7d00,r3              ; the live frame
        move    #>$7d20,r2              ; the result
        nop
        do      #<$10,>msb_smp
        bsr     msb_one
        nop
msb_smp:
        move    x:>$7d4b,a              ; g at the frame's end, exactly
        move    a1,x:>$7d41
; ---- MOCKTRON on the result, each sample, then its message ----------------------------------
msb_mtrn:
        move    x:>$7de4,x0             ; h and GATE's gain at the frame's end, exactly
        move    x0,x:>$7de0
        move    x:>$7de5,x0
        move    x0,x:>$7de2
        move    #>$c40,r7               ; its blocks as the boot left Y: cleared, flat (mk_initQ)
        nop
        nop
        move    y:(r7+$3d),a
        move    #>$4d4b55,x0
        cmp     x0,a
        beq     msb_tgo
        bsr     mk_initQ
msb_tgo:
        move    #>$7d20,r0
        nop
        do      #<$10,>msb_tlp
        move    #>$c00,r7
        move    x:(r0),a
        nop
        bsr     mk_chQ
        move    a,x:(r0)+
        move    #>$c40,r7
        move    x:(r0),a
        nop
        bsr     mk_chQ
        move    a,x:(r0)+
msb_tlp:
        nop
        bsr     mk_msgQ
        move    x:>$207,r0              ; --- displaced ---
        rts

; ---- one sample: r3 at its live L, r2 at its result L; the pointers in X move on ----------
msb_one:
        move    x:>$7d41,a              ; g a sample on
        move    x:>$7d42,x0
        add     x0,a
        move    a1,x:>$7d41
        move    x:>$7de0,a              ; h and GATE's gain a sample on
        move    x:>$7de1,x0
        add     x0,a
        move    a1,x:>$7de0
        move    x:>$7de2,a
        move    x:>$7de3,x0
        add     x0,a
        move    a1,x:>$7de2
        clr     a                       ; CRUSH's clock: this sample is taken when its count is 0
        move    a,x:>$7def
        move    x:>$7dee,a
        tst     a
        bne     msb_cdn
        move    #>$000001,x0
        move    x0,x:>$7def
        move    x:>$7dec,a
msb_cdn:
        move    #>$000001,x0
        sub     x0,a
        move    a1,x:>$7dee
; this sample's chosen gains, 8 words at Y:$c22 (a track not chosen: 0)
        move    x:>$7d44,r4
        move    #>$c22,r5
        move    #>$7d50,r0
        move    #$0,x0
        nop
        do      #<$8,>msb_row
        move    x:(r4)+,y0
        move    x:(r0)+,a
        tst     a
        move    y0,a
        teq     x0,a
        move    a,y:(r5)+
msb_row:
        move    r4,x:>$7d44             ; the next sample's gains, 8 words on
        move    x:>$7d4d,r4             ; ECO's sample
        move    x:>$7d45,r1
; L
        move    x:>$7d43,r0
        move    #>$20,n0
        move    #>$c22,r5
        clr     a
        do      #<$8,>msb_bl
        move    x:(r0)+n0,x0
        move    y:(r5)+,y0
        mac     y0,x0,a
msb_bl:
        asl     #$2,a,a                 ; B, as the mixdown forms MAIN
        move    a,x1                    ; limited as the mixdown's move limits it
        move    a,x:>$7d5c              ; and S's start
        move    x:(r3)+,x0
        move    x0,b                    ; live
        move    x:(r1)+,a               ; MASHUP's sample (the host port's high byte stale)
        asl     #$8,a,a
        move    a1,y1
        move    y1,a
        sub     x1,a
        move    a,x0                    ; M - B, limited
        move    x:>$7d41,y0             ; g
        mac     y0,x0,b                 ; live + g (M - B)
        move    x:>$7d5c,a
        mac     y0,x0,a                 ; S = B + g (M - B)
        move    a,x:>$7d5c
        move    x:>$7d4a,a              ; the F stage this frame: + h (T - S)
        tst     a
        beq     msb_nfl
        bsr     msb_fxl
        move    x:>$7d5c,x0
        sub     x0,a
        move    a,x0
        move    x:>$7de0,y0
        mac     y0,x0,b
msb_nfl:
        move    x:(r4)+,x0              ; + ECO
        move    x0,a
        asl     #$8,a,a
        move    a1,y1
        move    y1,a
        move    a,x0
        move    x:>$7d4e,y0
        mac     y0,x0,b
        move    b,x:>$7d5f
        move    x:>$7d5f,x0
        move    x0,x:(r2)+
; R
        move    x:>$7d43,a
        add     #>$000001,a
        move    a,r0
        move    #>$c22,r5
        nop
        clr     a
        do      #<$8,>msb_br
        move    x:(r0)+n0,x0
        move    y:(r5)+,y0
        mac     y0,x0,a
msb_br:
        asl     #$2,a,a
        move    a,x1
        move    a,x:>$7d5c
        move    x:(r3)+,x0
        move    x0,b
        move    x:(r1)+,a
        asl     #$8,a,a
        move    a1,y1
        move    y1,a
        sub     x1,a
        move    a,x0
        move    x:>$7d41,y0             ; g
        mac     y0,x0,b                 ; live + g (M - B)
        move    x:>$7d5c,a
        mac     y0,x0,a                 ; S = B + g (M - B)
        move    a,x:>$7d5c
        move    x:>$7d4a,a              ; the F stage this frame: + h (T - S)
        tst     a
        beq     msb_nfr
        bsr     msb_fxr
        move    x:>$7d5c,x0
        sub     x0,a
        move    a,x0
        move    x:>$7de0,y0
        mac     y0,x0,b
msb_nfr:
        move    x:(r4)+,x0              ; + ECO
        move    x0,a
        asl     #$8,a,a
        move    a1,y1
        move    y1,a
        move    a,x0
        move    x:>$7d4e,y0
        mac     y0,x0,b
        move    b,x:>$7d5f
        move    x:>$7d5f,x0
        move    x0,x:(r2)+
        move    r1,x:>$7d45
        move    r4,x:>$7d4d
        move    x:>$7d43,a              ; the next sample's track 1 L
        add     #>$000002,a
        move    a1,x:>$7d43
        rts

; ---- the six's F stage, one channel (L): T = F(S), S at $7d5c, T in a on return -------------
; gen.py writes it twice, L with its states at $7df0.., R at $7df8..; it uses a, x0, x1, y0, y1
; and the stage's value at $7d5e; b (the channel's result) is kept
msb_fxl:
        move    x:>$7d5b,a              ; CRUSH: one sample in N, its top bits
        tst     a
        beq     mfl_01
        move    x:>$7def,a              ; this sample is taken
        tst     a
        beq     mfl_02
        move    x:>$7d5c,a
        move    x:>$7ded,x0
        and     x0,a
        move    a1,x:>$7df6
mfl_02:
        move    x:>$7df6,a
        bra     mfl_03
mfl_01:
        move    x:>$7d5c,a
mfl_03:
        asr     #$3,a,a                 ; an eighth: the resonances' headroom (LP's states reach 4.8 near 16 kHz)
        move    a,x:>$7d5e
        ; LP DOWN and HP BUILD: each a 2-pole state variable filter (the topology-preserving form,
        ; 12 dB/oct, its resonance from the ColdFire's a1..a3); its states ic1, ic2; v1..v3 in
        ; $7d5d, $7df7, $7dff
        move    x:>$7d58,a
        tst     a
        beq     mfl_04
        move    x:>$7d5e,a              ; v3 = in - ic2
        move    x:>$7df1,x0
        sub     x0,a
        move    a,x:>$7dff
        clr     a                       ; v1 = a1 ic1 + a2 v3
        move    x:>$7df0,x0
        move    x:>$7de8,y0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d47,y0
        mac     y0,x0,a
        move    a,x:>$7d5d
        move    x:>$7df1,a              ; v2 = ic2 + a2 ic1 + a3 v3
        move    x:>$7df0,x0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d48,y0
        mac     y0,x0,a
        move    a,x:>$7df7
        asl     #$1,a,a                 ; ic2 = 2 v2 - ic2
        move    x:>$7df1,x0
        sub     x0,a
        move    a,x:>$7df1
        move    x:>$7d5d,a              ; ic1 = 2 v1 - ic1
        asl     #$1,a,a
        move    x:>$7df0,x0
        sub     x0,a
        move    a,x:>$7df0
        move    x:>$7df7,x0             ; low = v2
        move    x0,x:>$7d5e
mfl_04:
        move    x:>$7d59,a
        tst     a
        beq     mfl_05
        move    x:>$7d5e,a              ; v3 = in - ic2
        move    x:>$7df3,x0
        sub     x0,a
        move    a,x:>$7dff
        clr     a                       ; v1 = a1 ic1 + a2 v3
        move    x:>$7df2,x0
        move    x:>$7de9,y0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d4c,y0
        mac     y0,x0,a
        move    a,x:>$7d5d
        move    x:>$7df3,a              ; v2 = ic2 + a2 ic1 + a3 v3
        move    x:>$7df2,x0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d4f,y0
        mac     y0,x0,a
        move    a,x:>$7df7
        asl     #$1,a,a                 ; ic2 = 2 v2 - ic2
        move    x:>$7df3,x0
        sub     x0,a
        move    a,x:>$7df3
        move    x:>$7d5d,a              ; ic1 = 2 v1 - ic1
        asl     #$1,a,a
        move    x:>$7df2,x0
        sub     x0,a
        move    a,x:>$7df2
        move    x:>$7d5e,a              ; high = in - k v1 - v2
        move    x:>$7df7,x0
        sub     x0,a
        move    x:>$7d5d,x0
        move    x:>$7de7,y0
        mac     y0,x0,a
        mac     y0,x0,a
        move    a,x:>$7d5e
mfl_05:
        move    x:>$7d5a,a              ; WAH: Chamberlin's state variable filter, its band
        tst     a
        beq     mfl_06
        move    x:>$7df5,x0              ; low += f band
        move    x:>$7dea,y0
        move    x:>$7df4,a
        mac     y0,x0,a
        move    a,x:>$7df4
        move    a,x0
        move    x:>$7d5e,a              ; high = in - low - q band
        sub     x0,a
        move    x:>$7df5,x0
        move    x:>$7deb,y0
        mac     y0,x0,a
        mac     y0,x0,a
        move    a,x0
        move    x:>$7dea,y0             ; band += f high
        move    x:>$7df5,a
        mac     y0,x0,a
        move    a,x:>$7df5
        asr     #$1,a,a                 ; half the band: its peak 1.25
        move    a,x:>$7d5e
mfl_06:
        move    x:>$7d5e,x0             ; GATE's gain (1 while GATE is off), the eighth back
        move    x:>$7de2,y0
        clr     a
        mac     y0,x0,a
        asl     #$3,a,a
        rts

; ---- the six's F stage, one channel (R): T = F(S), S at $7d5c, T in a on return -------------
; gen.py writes it twice, L with its states at $7df0.., R at $7df8..; it uses a, x0, x1, y0, y1
; and the stage's value at $7d5e; b (the channel's result) is kept
msb_fxr:
        move    x:>$7d5b,a              ; CRUSH: one sample in N, its top bits
        tst     a
        beq     mfr_01
        move    x:>$7def,a              ; this sample is taken
        tst     a
        beq     mfr_02
        move    x:>$7d5c,a
        move    x:>$7ded,x0
        and     x0,a
        move    a1,x:>$7dfe
mfr_02:
        move    x:>$7dfe,a
        bra     mfr_03
mfr_01:
        move    x:>$7d5c,a
mfr_03:
        asr     #$3,a,a                 ; an eighth: the resonances' headroom (LP's states reach 4.8 near 16 kHz)
        move    a,x:>$7d5e
        ; LP DOWN and HP BUILD: each a 2-pole state variable filter (the topology-preserving form,
        ; 12 dB/oct, its resonance from the ColdFire's a1..a3); its states ic1, ic2; v1..v3 in
        ; $7d5d, $7df7, $7dff
        move    x:>$7d58,a
        tst     a
        beq     mfr_04
        move    x:>$7d5e,a              ; v3 = in - ic2
        move    x:>$7df9,x0
        sub     x0,a
        move    a,x:>$7dff
        clr     a                       ; v1 = a1 ic1 + a2 v3
        move    x:>$7df8,x0
        move    x:>$7de8,y0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d47,y0
        mac     y0,x0,a
        move    a,x:>$7d5d
        move    x:>$7df9,a              ; v2 = ic2 + a2 ic1 + a3 v3
        move    x:>$7df8,x0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d48,y0
        mac     y0,x0,a
        move    a,x:>$7df7
        asl     #$1,a,a                 ; ic2 = 2 v2 - ic2
        move    x:>$7df9,x0
        sub     x0,a
        move    a,x:>$7df9
        move    x:>$7d5d,a              ; ic1 = 2 v1 - ic1
        asl     #$1,a,a
        move    x:>$7df8,x0
        sub     x0,a
        move    a,x:>$7df8
        move    x:>$7df7,x0             ; low = v2
        move    x0,x:>$7d5e
mfr_04:
        move    x:>$7d59,a
        tst     a
        beq     mfr_05
        move    x:>$7d5e,a              ; v3 = in - ic2
        move    x:>$7dfb,x0
        sub     x0,a
        move    a,x:>$7dff
        clr     a                       ; v1 = a1 ic1 + a2 v3
        move    x:>$7dfa,x0
        move    x:>$7de9,y0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d4c,y0
        mac     y0,x0,a
        move    a,x:>$7d5d
        move    x:>$7dfb,a              ; v2 = ic2 + a2 ic1 + a3 v3
        move    x:>$7dfa,x0
        mac     y0,x0,a
        move    x:>$7dff,x0
        move    x:>$7d4f,y0
        mac     y0,x0,a
        move    a,x:>$7df7
        asl     #$1,a,a                 ; ic2 = 2 v2 - ic2
        move    x:>$7dfb,x0
        sub     x0,a
        move    a,x:>$7dfb
        move    x:>$7d5d,a              ; ic1 = 2 v1 - ic1
        asl     #$1,a,a
        move    x:>$7dfa,x0
        sub     x0,a
        move    a,x:>$7dfa
        move    x:>$7d5e,a              ; high = in - k v1 - v2
        move    x:>$7df7,x0
        sub     x0,a
        move    x:>$7d5d,x0
        move    x:>$7de7,y0
        mac     y0,x0,a
        mac     y0,x0,a
        move    a,x:>$7d5e
mfr_05:
        move    x:>$7d5a,a              ; WAH: Chamberlin's state variable filter, its band
        tst     a
        beq     mfr_06
        move    x:>$7dfd,x0              ; low += f band
        move    x:>$7dea,y0
        move    x:>$7dfc,a
        mac     y0,x0,a
        move    a,x:>$7dfc
        move    a,x0
        move    x:>$7d5e,a              ; high = in - low - q band
        sub     x0,a
        move    x:>$7dfd,x0
        move    x:>$7deb,y0
        mac     y0,x0,a
        mac     y0,x0,a
        move    a,x0
        move    x:>$7dea,y0             ; band += f high
        move    x:>$7dfd,a
        mac     y0,x0,a
        move    a,x:>$7dfd
        asr     #$1,a,a                 ; half the band: its peak 1.25
        move    a,x:>$7d5e
mfr_06:
        move    x:>$7d5e,x0             ; GATE's gain (1 while GATE is off), the eighth back
        move    x:>$7de2,y0
        clr     a
        mac     y0,x0,a
        asl     #$3,a,a
        rts
; ===========================================================================
; MOCKTRON (modules/mocktron, by Robbie), its generated code from its message on
; ===========================================================================
; ---- the ColdFire's message ----------------------------------------------------
mk_msgQ:
        move    #>$c40,r7
        move    x:>$205,r0
        nop
        nop
        move    x:(r0+$37),a
        and     #>$00ffff,a
        move    a1,x1
        move    x1,a
        and     #>$00c000,a
        move    #>$004000,x0
        cmp     x0,a
        bne     mk_dxQ
        clr     b
        move    x:(r0+$38),a
        and     #>$00ffff,a
        add     a,b
        move    x:(r0+$39),a
        and     #>$00ffff,a
        add     a,b
        move    x:(r0+$3a),a
        and     #>$00ffff,a
        add     a,b
        move    x:(r0+$3b),a
        and     #>$00ffff,a
        add     a,b
        move    x:(r0+$3c),a
        and     #>$00ffff,a
        add     a,b
        move    x:(r0+$3d),a
        and     #>$00ffff,a
        add     a,b
        move    x:(r0+$3e),a
        and     #>$00ffff,a
        add     a,b
        move    x:(r0+$3f),a
        and     #>$00ffff,a
        add     a,b
        tfr     b,a     a,y0
        and     #>$0000ff,a
        move    a1,x0
        move    x1,a
        and     #>$0000ff,a
        cmp     x0,a
        bne     mk_dxQ
        move    x1,a
        and     #>$001000,a
        tst     a
        bne     mk_miscQ
mk_filtQ:
        move    x1,a
        and     #>$000100,a
        move    a1,y:(r7-$3b)
        move    a1,y:(r7+$5)
        move    x:(r0+$3d),a
        and     #>$00ff00,a
        asr     #$8,a,a
        move    a1,x0
        move    x:(r0+$38),a
        and     #>$00ffff,a
        asl     #$8,a,a
        add     x0,a
        move    a1,y:(r7-$40)
        move    a1,y:(r7+$0)
        move    x:(r0+$3d),a
        and     #>$0000ff,a
        move    a1,x0
        move    x:(r0+$39),a
        and     #>$00ffff,a
        asl     #$8,a,a
        add     x0,a
        move    a1,y:(r7-$3f)
        move    a1,y:(r7+$1)
        move    x:(r0+$3e),a
        and     #>$00ff00,a
        asr     #$8,a,a
        move    a1,x0
        move    x:(r0+$3a),a
        and     #>$00ffff,a
        asl     #$8,a,a
        add     x0,a
        move    a1,y:(r7-$3e)
        move    a1,y:(r7+$2)
        move    x:(r0+$3e),a
        and     #>$0000ff,a
        move    a1,x0
        move    x:(r0+$3b),a
        and     #>$00ffff,a
        asl     #$8,a,a
        add     x0,a
        move    a1,y:(r7-$3d)
        move    a1,y:(r7+$3)
        move    x:(r0+$3f),a
        and     #>$00ff00,a
        asr     #$8,a,a
        move    a1,x0
        move    x:(r0+$3c),a
        and     #>$00ffff,a
        asl     #$8,a,a
        add     x0,a
        move    a1,y:(r7-$3c)
        move    a1,y:(r7+$4)
        bra     mk_dxQ
mk_miscQ:
        move    x1,a
        and     #>$000100,a
        move    a1,y:(r7-$24)
        move    a1,y:(r7+$1c)
        move    x1,a
        and     #>$000e00,a
        asr     #$9,a,a
        neg     a
        move    a1,y:(r7-$2d)
        move    a1,y:(r7+$13)
        move    x:(r0+$38),a
        and     #>$00ffff,a
        asl     #$7,a,a
        move    a1,y:(r7-$2e)
        move    a1,y:(r7+$12)
        move    x:(r0+$39),a
        and     #>$00ffff,a
        asl     #$7,a,a
        move    a1,y:(r7-$2a)
        move    a1,y:(r7+$16)
        move    x:(r0+$3a),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,a
        move    a1,y:(r7-$2c)
        move    a1,y:(r7+$14)
        move    x:(r0+$3b),a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,a
        move    a1,y:(r7-$2b)
        move    a1,y:(r7+$15)
        move    x:(r0+$3c),a
        and     #>$00ffff,a
        asl     #$7,a,a
        move    a1,y:(r7-$29)
        move    a1,y:(r7+$17)
        move    x:(r0+$3d),a
        and     #>$00ffff,a
        asl     #$7,a,a
        move    a1,y:(r7-$28)
        move    a1,y:(r7+$18)
        move    x:(r0+$3e),a
        and     #>$00ffff,a
        asl     #$7,a,a
        move    a1,y:(r7-$27)
        move    a1,y:(r7+$19)
        move    x:(r0+$3f),a
        and     #>$00ffff,a
        asl     #$7,a,a
        move    a1,y:(r7-$26)
        move    a1,y:(r7+$1a)
        move    y:(r7+$18),a
        move    a1,y:(r7-$23)
        move    a1,y:(r7+$1d)
        move    y:(r7+$18),a
        move    y:(r7+$19),x0
        sub     x0,a
        asl     a
        move    a1,y:(r7-$25)
        move    a1,y:(r7+$1b)
mk_dxQ:
        move    y:(r7+$3c),a
        move    a,n1
        nop
        nop
        move    n1,r7
        rts

; ===========================================================================
; one sample (a) through the chain, r7 its channel's block; out in a
; ===========================================================================
mk_chQ:
        asr     #$2,a,a                 ; 12 dB of headroom
        move    a,y:(r7+$20)
        move    y:(r7+$5),b
        tst     b
        beq     mk_nlcQ
        move    y:(r7+$20),b
        move    y:(r7+$8),a
        move    y:(r7+$9),a0
        sub     a,b                     ; x - s
        asr     #$5,b,b
        move    b,x1
        move    y:(r7+$0),x0
        mac     x1,x0,a                 ; s + k (x - s)
        move    a,y:(r7+$8)
        move    a0,y:(r7+$9)
        move    y:(r7+$20),b
        sub     a,b                     ; x - s'
        move    b,y:(r7+$20)              ; x - LP(x): the first high-pass
        move    y:(r7+$a),a
        move    y:(r7+$b),a0
        sub     a,b                     ; x - s
        asr     #$5,b,b
        move    b,x1
        move    y:(r7+$0),x0
        mac     x1,x0,a                 ; s + k (x - s)
        move    a,y:(r7+$a)
        move    a0,y:(r7+$b)
        move    y:(r7+$20),b
        sub     a,b                     ; x - s'
        move    b,y:(r7+$20)              ; the second
mk_nlcQ:
        move    y:(r7+$20),b
        move    y:(r7+$c),a
        move    y:(r7+$d),a0
        sub     a,b                     ; x - s
        move    b,x1
        move    y:(r7+$1),x0
        mac     x1,x0,a                 ; s + k (x - s)
        move    a,y:(r7+$c)
        move    a0,y:(r7+$d)
        move    y:(r7+$20),b
        sub     a,b                     ; x - s'
        move    a,x1                    ; LP(x)
        move    y:(r7+$2),x0
        mpy     x1,x0,a
        asl     #$2,a,a
        move    y:(r7+$20),b
        add     b,a                     ; x + (A - 1) LP(x)
        move    a,y:(r7+$20)
        move    y:(r7+$20),b
        move    y:(r7+$e),a
        move    y:(r7+$f),a0
        sub     a,b                     ; x - s
        move    b,x1
        move    y:(r7+$3),x0
        mac     x1,x0,a                 ; s + k (x - s)
        move    a,y:(r7+$e)
        move    a0,y:(r7+$f)
        move    y:(r7+$20),b
        sub     a,b                     ; x - s'
        move    b,x1                    ; x - LP(x)
        move    y:(r7+$4),x0
        mpy     x1,x0,a
        asl     #$2,a,a
        move    y:(r7+$20),b
        add     b,a                     ; x + (A - 1) HP(x)
        move    y:(r7+$1c),b
        tst     b
        beq     mk_ndQ
        move    a,x0
        move    y:(r7+$12),x1
        mpy     x1,x0,a
        move    y:(r7+$13),b
        normf   b1,a                    ; x 2^k
        move    y:(r7+$14),x0
        add     x0,a
        move    #>$7fffff,x0
        cmp     x0,a
        tgt     x0,a
        move    #>$800000,x0
        cmp     x0,a
        tlt     x0,a
        move    a,x0                    ; z
        mpy     x0,x0,a
        move    a,x1
        mpyi    #>$2aaaab,x1,a          ; z^2 / 3
        move    a,x1
        mpy     x1,x0,a                 ; z^3 / 3
        neg     a
        add     x0,a
        move    y:(r7+$15),x0
        sub     x0,a
        move    a,x0
        move    y:(r7+$16),x1
        mpy     x1,x0,a
        tfr     a,b                     ; the DC blocker: x - x' + R y'
        move    y:(r7+$11),x0
        mpyi    #>$7fd150,x0,a
        add     b,a
        move    y:(r7+$10),x0
        sub     x0,a
        move    b,y:(r7+$10)
        move    a,y:(r7+$11)
mk_ndQ:
        move    a,x0
        move    y:(r7+$17),x1
        mpy     x1,x0,a
        asl     #$4,a,a                 ; full scale again
        move    y:(r7+$1d),b
        tst     b
        beq     mk_sxQ
        tfr     a,b
        abs     b
        move    y:(r7+$19),x0
        cmp     x0,b
        ble     mk_sxQ
        move    b,y:(r7+$1e)
        sub     x0,b
        move    y:(r7+$1b),x0
        cmp     x0,b
        bge     mk_ssatQ
        move    b,y:(r7+$1f)
        move    b,x0
        mpy     x0,x0,b
        move    b,x1
        move    y:(r7+$1a),x0
        mpy     x1,x0,b
        asl     #$2,b,b
        neg     b
        move    y:(r7+$1f),x0
        add     x0,b
        move    y:(r7+$19),x0
        add     x0,b
        bra     mk_ssgnQ
mk_ssatQ:
        move    y:(r7+$18),b
mk_ssgnQ:
        tst     a
        bge     mk_sposQ
        neg     b
mk_sposQ:
        tfr     b,a     a,y0            ; (the parallel move: a stock form; y0 is free)
mk_sxQ:
        rts

; ===========================================================================
; the first frame (or Y as the boot left it): both blocks cleared (flat, 0 dB, SAFETY off until the
; ColdFire's first message), the filters' k as the ColdFire will send them
; ===========================================================================
mk_initQ:
        move    y:(r7+$3c),x1           ; saved already: kept
        clr     b
        move    #>$c00,r0
        nop
        nop
        do      #<$80,>mk_i1Q
        move    b,y:(r0)+
mk_i1Q:
        nop
        move    #>$200000,a             ; OUT 0 dB
        move    a1,y:(r7-$29)
        move    a1,y:(r7+$17)
        move    #>$1cf8e,a
        move    a1,y:(r7-$3f)
        move    a1,y:(r7+$1)
        move    #>$570e25,a
        move    a1,y:(r7-$3d)
        move    a1,y:(r7+$3)
        move    #>$4d4b55,a
        move    a1,y:(r7+$3d)
        move    x1,y:(r7+$3c)
        rts

; ===========================================================================
; The light to the ColdFire (A P:$2ee, `move x:>$203,r1`, after the MAIN pack): three bytes in the
; low byte of the low word of MAIN's longs 23..25 in the read-back about to go (x:$206 + $100 + 2i +
; 1; the pack left that byte zero): $a5, SAFETY's light (bit 0 L, bit 1 R), the sum of the two mod
; 256. The ColdFire clears them again. Free here: the data ALU, r1, n1; r0 (reloaded as stock left
; it); r7 rides in n1.
; ===========================================================================
mk_pubQ:
        move    r7,a
        move    a,n1
        move    #>$c40,r7
        move    x:>$206,a
        add     #>$00012e,a             ; + $100, + long 23
        move    a,r0
        move    #>$0000a5,x0
        bsr     mk_pbyQ
        clr     b
        move    y:(r7-$22),a
        tst     a
        beq     mk_pl1Q
        move    #>$000001,b
mk_pl1Q:
        move    y:(r7+$1e),a
        tst     a
        beq     mk_pl2Q
        move    #>$000002,x0
        add     x0,b
mk_pl2Q:
        clr     a
        move    a,y:(r7-$22)
        move    a,y:(r7+$1e)
        move    b,x0
        bsr     mk_pbyQ
        move    #>$0000a5,a
        add     x0,a
        and     #>$0000ff,a
        move    a1,x0
        bsr     mk_pbyQ
        move    n1,r7
        move    x:>$205,r0              ; r0 as P:$2ec left it
        move    x:>$203,r1              ; --- displaced ---
        rts
; x0 into the low byte of the long at r0's low word; r0 to the next long
mk_pbyQ:
        move    x:(r0+1),a
        and     #>$ffff00,a
        add     x0,a
        move    a,x:(r0+1)
        lua     (r0+2),r0
        rts
