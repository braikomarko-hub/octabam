; ---------------------------------------------------------------------------
; MASHBUS -- the master bus of payload A (core 0): MASHUP on the tracks you
; choose, then MOCKTRON, on MAIN. Derived from Robbie's MASHUP and MOCKTRON
; (GPL-2.0-or-later).
;
; GENERATED from mashbus.tmpl.asm by gen.py, which appends MOCKTRON's own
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
;   $7d50..$7d57  the mask a track a word (0: not chosen)   $7d5f a scratch word
;   $7d60..$7ddf  the frame's MAIN gains, 16 x 8 (copied while MASHUP plays)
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
        move    x:>$7d41,a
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
        move    x:>$7d46,a              ; the gains not copied (the block came after msb_main read
        tst     a                       ; it): MASHUP waits a frame, g stays 0
        bne     msb_dec
        clr     a
        move    a,x:>$7d4b
msb_dec:
; ---- MASHUP this frame: g at either end (msb_main copied the gains if it was last frame) --
        move    x:>$7d41,x0
        move    x:>$7d4b,a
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
        move    x:(r3)+,x0
        move    x0,b                    ; live
        move    x:(r1)+,a               ; MASHUP's sample (the host port's high byte stale)
        asl     #$8,a,a
        move    a1,y1
        move    y1,a
        sub     x1,a
        move    a,x0                    ; M - B, limited
        move    x:>$7d41,y0             ; g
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
        move    x:(r3)+,x0
        move    x0,b
        move    x:(r1)+,a
        asl     #$8,a,a
        move    a1,y1
        move    y1,a
        sub     x1,a
        move    a,x0
        move    x:>$7d41,y0
        mac     y0,x0,b
        move    b,x:>$7d5f
        move    x:>$7d5f,x0
        move    x0,x:(r2)+
        move    r1,x:>$7d45
        move    x:>$7d43,a              ; the next sample's track 1 L
        add     #>$000002,a
        move    a1,x:>$7d43
        rts

; ===========================================================================
; MOCKTRON (modules/mocktron, by Robbie), its generated code from its message on
; ===========================================================================
@MOCKTRON@
