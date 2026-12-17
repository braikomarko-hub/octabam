; ---------------------------------------------------------------------------
; MASHBUS -- the master bus of payload A (core 0): MASHUP on the tracks you
; choose, then FET76, then VCA160, on MAIN. Derived from Robbie's MASHUP and
; MOCKTRON (GPL-2.0-or-later), with MaMarko's FET76 and VCA160.
;
; GENERATED (do not edit) from mashbus.tmpl.asm by gen.py, which appends FET76's and
; VCA160's own generated code with their labels renamed. Edit the template.
;
; THE BUS RUNS ONE FRAME LATE (16 samples, 0.36 ms), always, in two parts:
;   msb_main, P:$2d5 (`move x:>$206,r0`, replayed): core 0 has just mixed the
;     frame's 16 samples into the ring half at x:$203 (8 words a sample: cue
;     L, cue R, MAIN L, MAIN R, ...). Each MAIN pair is taken out and the
;     previous frame's result put in its place; while MASHUP plays, the
;     frame's MAIN gains are copied too (the cue mix reuses Y:$40..$5f). At
;     most about 700 cycles, so the recorders' pack and the cue mix that
;     follow are where stock has them, within the time ESAI's DMA leaves.
;   msb_heavy, P:$35d (`move x:>$207,r0`, replayed): after the cue mix, the
;     frame taken out goes through MASHUP, FET76 and VCA160 into the result
;     the next frame's msb_main puts in. FET76 and VCA160 run as their procs
;     run on a track, 16 frames a call.
; MAIN, its read-back (the recorders, USB) and the cue's MAIN share are one
; frame behind the mixdown, the same with the bus idle. With MASHUP and both
; stages off a frame goes out as it came in, a frame late.
;
; The ColdFire's block, at this frame's bank + $320 (x:$207 + $320), one
; halfword a word (the host port's high byte is stale):
;   hw 0       g, MASHUP's share at the frame's end, 0..$7fff ($7fff = 1)
;   hw 1..32   MASHUP's 16 x (L, R), each a sample's top 16 bits
;   hw 33      the tracks MASHUP replaces, bit k = track k + 1
;   hw 34      bit 0 FET76 on, bit 1 VCA160 on
;   hw 35..41  FET76's seven knobs, 0..127 (its slots 0..6)
;   hw 42..48  VCA160's seven knobs, 0..127 (its slots 0..6; KEY forced OFF)
;   hw 49      $4d42 ('MB'): the block is the ColdFire's; anything else, the
;              bus is idle (SRAM as the boot left it)
;
; MASHUP: out = live + g (M - B), B the chosen tracks' share of MAIN,
; formed as the mixdown forms MAIN (each track's mac with its MAIN gain,
; asl #2, the move's limit), so live - B holds the other tracks and the
; inputs exactly. MASTER TRACK (MAIN is track 8 alone): the ColdFire plays
; no MASHUP; B would be MAIN itself, and is.
;
; Registers. Free at P:$2d5: r0 n0 r1 n1 and the data ALU; m0 is $ffffff
; (P:$2d3). Used at either hook and not kept: r2 r3 r4 r5 r7 n3 n4 n5 n7;
; at P:$35d also r0 r1 n0 (the replay loads r0, P:$35f r1). Stock writes each
; before it reads it again, on both paths (r2 P:$385; r3 P:$3a5 or $421; r4
; P:$2f2 and $36c; r5 P:$3b1 or $5ce; r7 P:$3ae or $426; n3 P:$48a; n4 P:$3b7
; or $490; n7 P:$42a; n0 and n5 where their users set them); OCTA303 SEAM's
; hook at P:$39c writes its own. m5: the effects set it to $ffffff, the
; value the mixdown's linear r5 already has. r6, m0 and m6 are not touched:
; the effects' knob reads x:(r6+k) are rewritten to x:(r7+$30+k) (slot 6,
; page 2's, is x:(r6+$c)). Every instruction form here has a stock site or a
; register row (tools/build/dsp_forms.py); FET76's and VCA160's are theirs,
; as shipped.
;
; X:$7d00..$7dff (stock's unreferenced X:$7a92..$7fff, no DMA in its 8K
; block; OCTA303 SEAM's X:$7c00..$7cff below):
;   $7d00..$7d1f  the frame taken out (L, R)  $7d20..$7d3f  the result to put in
;   $7d40 magic   $7d41 g   $7d42 g's step   $7d43 the tracks' sample pointer
;   $7d44 the gains' pointer   $7d45 the MASHUP sample pointer
;   $7d46 1 when msb_main copied this frame's gains   $7d48 the stages   $7d49 the mask   $7d4b g at the end
;   $7d4e FET76 on last frame   $7d4f VCA160 on last frame
;   $7d50..$7d57  the mask a track a word (0: not chosen)   $7d5f a scratch word
;   $7d80..$7dbf  FET76's r7 block (its slots $00..$25, knobs 0-5 at $30..$35, 6 at $3c)
;   $7dc0..$7dff  VCA160's r7 block (its slots $00..$0b, knobs 0-5 at $30..$35, 6 at $3c)
; Y:$c00..$c7f   the frame's MAIN gains, 16 x 8 (copied while MASHUP plays)
; Y:$c80..$c87   a sample's chosen tracks' gains, the others 0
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
        move    a,x:>$7d4e
        move    a,x:>$7d4f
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
        move    #>$c00,r5
        move    #$c,n4
        nop
        do      #<$10,>msb_gc
        do      #<$8,>msb_gr
        move    y:(r4)+,y0
        move    y0,y:(r5)+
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
        move    a,x:>$7d4b              ; g's end and the stages: 0 unless the block says
        move    a,x:>$7d48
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
        move    x:(r7+$342),a           ; hw 34, the stages
        and     #>$000003,a
        move    a1,x:>$7d48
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
        bra     msb_stg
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
        move    #>$000c00,a             ; the copied gains of sample 0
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
; ---- the stages on the result ---------------------------------------------------------
msb_stg:
        bsr     msb_knobs
        move    x:>$7d48,a
        and     #>$000001,a
        tst     a
        beq     msb_f0
        move    x:>$7d4e,a              ; turned on: its state from the start, as on a track
        tst     a
        bne     msb_f1
        move    #>$7d80,r7
        nop
        nop
        bsr     msbf_init
        move    #>$000001,x0
        move    x0,x:>$7d4e
msb_f1:
        move    #>$7d20,r0
        move    #>$7d80,r7
        move    #$10,n7
        nop
        bsr     msbf_proc
        bra     msb_vs
msb_f0:
        clr     a
        move    a,x:>$7d4e
msb_vs:
        move    x:>$7d48,a
        and     #>$000002,a
        tst     a
        beq     msb_v0
        move    x:>$7d4f,a
        tst     a
        bne     msb_v1
        move    #>$7dc0,r7
        nop
        nop
        bsr     msbv_init
        move    #>$000001,x0
        move    x0,x:>$7d4f
msb_v1:
        move    #>$7d20,r0
        move    #>$7dc0,r7
        move    #$10,n7
        nop
        bsr     msbv_proc
        bra     msb_hx
msb_v0:
        clr     a
        move    a,x:>$7d4f
msb_hx:
        move    x:>$207,r0              ; --- displaced ---
        rts

; ---- one sample: r3 at its live L, r2 at its result L; the pointers in X move on ----------
msb_one:
        move    x:>$7d41,a              ; g a sample on
        move    x:>$7d42,x0
        add     x0,a
        move    a1,x:>$7d41
; this sample's chosen gains, 8 words at Y:$c80 (a track not chosen: 0)
        move    x:>$7d44,r4
        move    #>$c80,r5
        move    #>$7d50,r0
        move    #$0,x0
        nop
        do      #<$8,>msb_row
        move    y:(r4)+,y0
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
        move    #>$c80,r5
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
        move    #>$c80,r5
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

; ---- the knobs: hw 35..48, (hw & $7f) << 16, into each effect's block ---------------------------
msb_knobs:
        move    x:>$207,a
        add     #>$000343,a             ; hw 35
        move    a,r1
        move    #>$7db0,r0
        nop
        nop
        do      #<$6,>msb_kf
        move    x:(r1)+,a
        and     #>$00007f,a
        asl     #$10,a,a
        move    a1,x0
        move    x0,x:(r0)+
msb_kf:
        move    x:(r1)+,a               ; slot 6 is page 2's: x:(r6+$c), here $3c
        and     #>$00007f,a
        asl     #$10,a,a
        move    a1,x0
        move    x0,x:>$7dbc
        move    #>$7df0,r0
        nop
        nop
        do      #<$6,>msb_kv
        move    x:(r1)+,a
        and     #>$00007f,a
        asl     #$10,a,a
        move    a1,x0
        move    x0,x:(r0)+
msb_kv:
        move    x:(r1)+,a
        and     #>$00007f,a
        asl     #$10,a,a
        move    a1,x0
        move    x0,x:>$7dfc
        clr     a
        move    a,x:>$7df3              ; VCA160's KEY: OFF, its own signal
        rts

; ===========================================================================
; FET76 (modules/fet76), its generated code, labels msbf_*
; ===========================================================================
msbf_init:
        clr     a
        move    a,x:(r7+$10)            ; C27 empty
        move    a,x:(r7+$11)            ; C22 empty
        move    a,x:(r7+$13)
        move    a,x:(r7+$14)
        move    #$40,a                 ; (short immediate: bits 23-16)
        move    a,x:(r7+$12)            ; G = 1
        rts

msbf_proc:
        move    #>$ffffff,m5
        move    #>$fab1e0,r4            ; the P table: EXP, KA, KR, BTN, EPS
; ===========================================================================
; PER BLOCK
; ===========================================================================
; ---- INPT: GIN/32 = 2^g, g = (w - 1/2) GK - 5/32 --------------------------------
        move    x:(r7+$30),a
        and     #>$7fffff,a
        sub     #>$400000,a
        move    a,x0
        move    #>$282d51,y1
        mpy     x0,y1,a
        add     #>$ec0000,a
        bsr     msbf_f76_exp
        move    y1,x:(r7+$00)
        move    b1,x:(r7+$01)
; ---- OUTP: 32 GOUT = 2^g, g = (w - 1/2) GK + 5/32 -------------------------------
        move    x:(r7+$31),a
        and     #>$7fffff,a
        sub     #>$400000,a
        move    a,x0
        move    #>$282d51,y1
        mpy     x0,y1,a
        add     #>$140000,a
        bsr     msbf_f76_exp
        move    y1,x:(r7+$02)
        move    b1,a                    ; the count: split it, so no single normf
        move    #>$fffff9,x0            ; shifts left by more than 7 (the 8 guard
        cmp     x0,a                    ; bits): c1 = max(c, -7), c2 = c - c1
        tlt     x0,a
        move    a1,x:(r7+$03)           ; c1
        move    a,x0
        sub     x0,b
        move    b1,x:(r7+$0d)           ; c2 (0 .. -4)
; ---- RATI: the button's row (5 values; above 4 = ALL) ---------------------------
        move    x:(r7+$34),a
        and     #>$7f0000,a
        asr     #$10,a,a
        move    #>$000004,x0
        cmp     x0,a
        tgt     x0,a                    ; above 4: ALL
        asl     #$3,a,a                 ; x8 words a row
        add     #>$000063,a
        move    a1,n5
        move    r4,r5
        nop
        move    (r5)+n5
        nop
        move    p:(r5)+,x0
        move    x0,x:(r7+$07)           ; YT
        move    p:(r5)+,x0
        move    x0,x:(r7+$08)           ; IS4
        move    p:(r5)+,x0
        move    x0,x:(r7+$09)           ; SW
        move    p:(r5)+,x0
        move    x0,x:(r7+$0a)           ; T64
        move    p:(r5)+,x0
        move    x0,x:(r7+$0c)           ; ABI's attack shift
        move    p:(r5)+,x0
        move    x0,x:(r7+$23)           ; ABI flag
; ---- ATK: ka from the table; 0 = OFF (the threshold out of reach) --------------
        move    x:(r7+$32),a
        and     #>$7fffff,a
        move    x:(r7+$0c),x0
        sub     x0,a                    ; ALL: three times slower
        move    #$01,x0                 ; (short immediate: bits 23-16)
        cmp     x0,a
        tlt     x0,a                    ; never below ATK 1
        move    #>$000021,y0
        bsr     msbf_f76_tab
        move    a,x:(r7+$04)            ; ka
        move    x:(r7+$32),a
        and     #>$7f0000,a
        move    #>$7fffff,x0
        tst     a
        move    x:(r7+$07),a
        teq     x0,a                    ; OFF: YT out of reach
        move    a,x:(r7+$07)
; ---- REL: kr from the table ------------------------------------------------------
        move    x:(r7+$33),a
        and     #>$7fffff,a
        move    #>$000042,y0
        bsr     msbf_f76_tab
        move    a,x:(r7+$05)            ; kr
; ---- REV (page 2, slot 6: x:(r7+$3c)) and ALL: the FET's residue -------------------
        move    x:(r7+$3c),a
        and     #>$7f0000,a
        move    #>$000001,x0
        clr     b
        tst     a
        tne     x0,b                    ; BLUE: 1
        move    x:(r7+$23),a
        asl     #$1,a,a                 ; ALL: 2
        add     a,b
        add     #>$00008b,b
        move    b1,n5
        move    r4,r5
        nop
        move    (r5)+n5
        nop
        move    p:(r5),x0
        move    x0,x:(r7+$0b)           ; eps
; ---- MIX: value/128, 127 pinned to full scale ------------------------------------
        move    x:(r7+$35),a
        and     #>$7f0000,a
        move    #$7f,x0                 ; (short immediate: bits 23-16)
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a
        move    a1,x:(r7+$06)
        move    #$1,n0
; ===========================================================================
; THE SAMPLE LOOP
; ===========================================================================
        do      n7,>msbf_f76_end
; ---- INPUT: a = x GIN/32, both channels; A = the larger --------------------------
        move    x:(r7+$00),y1
        move    x:(r7+$01),b
        move    x:(r0),x0
        mpy     x0,y1,a
        normf   b1,a
        move    a,x:(r7+$19)            ; aL
        move    x:(r0+n0),x0
        mpy     x0,y1,a
        normf   b1,a
        move    a,x:(r7+$1a)            ; aR
        move    x:(r7+$19),a
        abs     a
        move    x:(r7+$1a),b
        abs     b
        cmp     a,b
        tlt     a,b                     ; the larger
        move    b,x:(r7+$18)            ; A
; ---- C27 <-> C22, C22 released ------------------------------------------------------
        move    x:(r7+$10),a
        move    x:(r7+$11),x0
        sub     x0,a                    ; d = uA - uB
        move    a,x0
        move    #>$009929,y1
        move    x:(r7+$10),a
        mac     -x0,y1,a                ; uA - d KXA
        move    a,x:(r7+$10)
        move    #>$000f59,y1
        move    x:(r7+$11),a
        mac     x0,y1,a                 ; uB + d KXB
        move    x:(r7+$11),x0
        move    x:(r7+$05),y1
        mac     -x0,y1,a                ; - uB kr
        move    a,x:(r7+$11)
; ---- the charge test: t = A G0 - YT against uA/(4S) ---------------------------------
        move    x:(r7+$18),x0
        move    x:(r7+$12),y1           ; G0/2
        mpy     x0,y1,a
        asl     #$1,a,a                 ; A G0
        move    a,x:(r7+$1b)            ; yG
        move    x:(r7+$07),x0
        sub     x0,a
        move    a,x:(r7+$1c)            ; t
; ---- w/16384 = ka A G0^2 S/512, lam = w/(1 + w) -------------------------------------
        move    x:(r7+$1b),x0
        mpy     x0,y1,a
        asl     #$1,a,a                 ; A G0^2
        move    a,x0
        move    x:(r7+$04),y1
        mpy     x0,y1,a                 ; ka A G0^2
        move    a,x0
        move    x:(r7+$09),y1
        mpy     x0,y1,a                 ; w/16384, 48 bits
        move    a1,x:(r7+$1d)
        move    a0,x:(r7+$1e)
        add     #>$000200,a             ; (1 + w)/16384
        tfr     a,b
        clb     b,a
        normf   a1,b                    ; the divisor in [0.5, 1)
        move    a1,x:(r7+$1f)
        move    b,x0
        move    x:(r7+$1f),b
        move    x:(r7+$1d),a
        move    x:(r7+$1e),a0
        normf   b1,a                    ; the dividend, by the same count
        move    a1,x1
        move    x1,a
        andi    #$fe,ccr                ; y1 = a1 / x0 (DISTORX's dtx_div, inline: the
        do      #$18,>msbf_f76_dv1           ; cycle count prices a counted loop, not a
        div     x0,a                    ; loop inside a callee)
msbf_f76_dv1:
        move    a0,y1
        move    y1,x:(r7+$1d)           ; lam
; ---- u' = (1 - lam) c0 + lam (1 + 2 uA), in u/8 ---------------------------------
        move    x:(r7+$10),x0
        move    x:(r7+$04),y1           ; ka
        move    x0,a                    ; uA8, still in x0
        mac     -x0,y1,a                ; (1 - ka) uA8
        asr     #$2,a,a                 ; /4
        move    x:(r7+$0a),x0           ; T64
        mac     -x0,y1,a
        mac     -x0,y1,a                ; c0/32 = (1-ka) uA8/4 - 2 ka T64
        move    a,x0                    ; c32
        move    x:(r7+$1d),y1           ; lam
        move    x0,a
        mac     -x0,y1,a                ; (1 - lam) c32
        asl     #$2,a,a
        tfr     a,b                     ; (1 - lam) c0/8
        move    x:(r7+$10),a
        add     #>$080000,a             ; (1 + 2 uA)/16
        move    a,x0
        mac     x0,y1,b
        mac     x0,y1,b                 ; + lam (1 + 2 uA)/8: u'/8
        move    x:(r7+$10),x0
        move    x:(r7+$04),y1
        move    x0,a
        mac     -x0,y1,a
        move    #>$600000,x0
        mac     x0,y1,a                 ; the rail: (1 - ka) uA8 + ka EMAX/8
        cmp     a,b
        tgt     a,b
        move    x:(r7+$10),a
        cmp     a,b
        tlt     a,b                     ; never below uA
        move    b,x1                    ; u'/8
        move    a,x0                    ; uA8, still in a
        move    x:(r7+$08),y1           ; 1/(4S)
        mpy     x0,y1,b                 ; uA/(32 S)
        move    x:(r7+$1c),a            ; t
        cmp     b,a                     ; t - uA/(32 S)
        move    x0,a                    ; uA8, still in x0
        tgt     x1,a                    ; the diode conducts: C27 charges
        move    a,x:(r7+$10)
; ---- G/2 = (1/16)/(1/8 + uA8) -----------------------------------------------------
        add     #>$100000,a
        move    a,x0
        move    #$08,a                 ; (short immediate: bits 23-16)
        andi    #$fe,ccr                ; y1 = a1 / x0, inline
        do      #$18,>msbf_f76_dv2
        div     x0,a
msbf_f76_dv2:
        move    a0,y1
        move    y1,x:(r7+$12)           ; g2
; ---- DZ/2 = 512 eps uA8 g2^3 ------------------------------------------------------
        move    y1,x0
        mpy     x0,x0,a                 ; g2^2
        move    a,x0
        mpy     x0,y1,a                 ; g2^3
        move    a,x0
        move    x:(r7+$10),y1
        mpy     x0,y1,a                 ; uA8 g2^3
        move    a,x0
        move    x:(r7+$0b),y1
        mpy     x0,y1,a                 ; eps uA8 g2^3
        asl     #$9,a,a
        move    a,x:(r7+$20)            ; DZ/2
; ---- the gain cell, the residue, OUTPUT, the class-A stage: L ---------------------
        move    x:(r7+$19),x0
        move    x:(r7+$13),y0
        bsr     msbf_f76_chan
        move    y0,x:(r7+$13)
        move    a,x:(r7+$21)            ; wet L
        move    x:(r7+$1a),x0
        move    x:(r7+$14),y0
        bsr     msbf_f76_chan
        move    y0,x:(r7+$14)
        move    a,x:(r7+$22)            ; wet R
; ---- MIX, per channel -------------------------------------------------------------
        move    x:(r7+$06),y1
        move    x:(r0),b                ; dry L
        move    x:(r7+$21),a
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+
        move    x:(r0),b                ; dry R
        move    x:(r7+$22),a
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+
msbf_f76_end:
        nop
        rts

; ---------------------------------------------------------------------------
; msbf_f76_chan -- one channel: in x0 = a (the signal /32), y0 = its DC state;
; out a = the channel after OUTPUT and the class-A stage, y0 = the new DC
; state. Branchless.
; ---------------------------------------------------------------------------
msbf_f76_chan:
        move    x0,x:(r7+$24)           ; a
        mpy     x0,x0,a                 ; a^2
        move    a,x0
        move    x:(r7+$20),y1
        mpy     x0,y1,a
        asl     #$1,a,a                 ; e = DZ a^2
        move    a,x1
        move    x1,a
        sub     y0,a                    ; e - m
        move    a,x0
        move    #>$002554,y1
        move    y0,a
        mac     x0,y1,a                 ; m + (e - m) KDC
        move    a,y0                    ; the new DC state
        move    x1,a
        sub     y0,a                    ; e - m
        move    x:(r7+$24),x0
        move    x:(r7+$12),y1
        mac     x0,y1,a
        mac     x0,y1,a                 ; v = a G + e - m
        move    a,x0
        move    x:(r7+$02),y1
        mpy     x0,y1,a
        move    x:(r7+$03),b
        normf   b1,a                    ; z = v x 32 GOUT: up to 7 bits, in the guard bits
        move    a,x0                    ; limited
        move    x0,a
        move    x:(r7+$0d),b
        normf   b1,a                    ; the rest, at most x 16 of a limited word
        move    a,x0                    ; limited to full scale
        move    x0,x:(r7+$25)
        mpy     x0,x0,a
        move    a,y1                    ; z^2
        mpy     x0,y1,a                 ; z^3
        move    a,x0
        move    #>$028f5c,y1
        move    x:(r7+$25),a
        mac     -x0,y1,a                ; z - 0.02 z^3
        rts

; ---------------------------------------------------------------------------
; msbf_f76_tab -- a = the P table at y0 + (a >> 18), interpolated by a's low 18 bits
; (a = a knob word, value << 16 | fraction). Uses x0 x1 y0 y1 b r5 n5.
; ---------------------------------------------------------------------------
msbf_f76_tab:
        move    a,x1
        asr     #$12,a,a                ; idx
        add     y0,a
        move    a1,n5
        move    x1,a
        and     #>$3ffff,a
        asl     #$5,a,a                 ; frac
        move    r4,r5
        move    a,x0
        move    (r5)+n5
        move    p:(r5)+,y0              ; T[i]
        move    p:(r5),b                ; T[i+1]
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        rts

; ---------------------------------------------------------------------------
; msbf_f76_exp -- 2^g, g = a (gain bits / 32): y1 = the EXP mantissa 2^f/2,
; b1 = normf's count -(n + 1) (as in VCA160's VCA). Uses x0 x1 y0 b r5 n5.
; ---------------------------------------------------------------------------
msbf_f76_exp:
        move    a,x1                    ; g, limited
        move    x1,a
        asr     #$12,a,a                ; n
        move    a1,b
        add     #$1,b                    ; the 6-bit immediate (one word)
        neg     b                       ; -(n + 1)
        move    b1,x:(r7+$23)
        move    x1,a
        and     #>$3ffff,a              ; 32 g - n, as 18 bits
        move    a1,x1
        move    x1,a
        asr     #$d,a,a                 ; idx
        add     #>$000000,a
        move    a1,n5
        move    x1,a
        and     #>$1fff,a
        asl     #$a,a,a                 ; frac
        move    r4,r5
        move    a,x0
        move    (r5)+n5
        move    p:(r5)+,y0
        move    p:(r5),b
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a
        move    a,y1                    ; the mantissa, in [0.5, 1]
        move    x:(r7+$23),b
        rts
; ===========================================================================
; VCA160 (modules/vca160), its generated code, labels msbv_*, its table the second one
; ===========================================================================
msbv_init:
        clr     a
        move    a,x:(r7+$07)            ; the detector, empty
        move    a,x:(r7+$08)
        rts

msbv_proc:
        move    #>$ffffff,m5
        move    #>$fab2e0,r4            ; the P table: LOG, EXP
; ===========================================================================
; PER BLOCK
; ===========================================================================
; ---- THRS: T/32 = THLO + x THSPAN (x = knob * 128/127, below 1.0) ------------
        move    x:(r7+$30),a
        and     #>$7fffff,a
        move    a,x0
        move    #>$010204,y1
        mac     x0,y1,a
        move    a,x0                    ; x
        move    #>$427046,y1
        move    #>$bd8fba,a
        mac     x0,y1,a
        move    a,x:(r7+$00)            ; T/32
; ---- RATI: k/2, 0 .. 0.496 over 0..100, then 0.5 .. 1.0 over 101..127 -------
        move    x:(r7+$31),a
        and     #>$7fffff,a
        move    a,x0                    ; w = knob/128
        move    #>$5143bf,y1
        mpy     x0,y1,b                 ; the 160: k/2 = w K1
        move    b,y0
        move    #>$640000,y1
        sub     y1,a                    ; w - 100/128
        move    a,x0
        move    #>$4bda13,y1
        mpy     x0,y1,a                 ; (w - 100/128) K2/4
        asl     #$2,a,a
        add     #>$400000,a             ; the 160A: 1/2 + (w - 100/128) K2
        move    a,x1
        move    x:(r7+$31),a
        and     #>$7fffff,a
        move    #>$640000,y1
        cmp     y1,a                    ; w - 100/128
        move    x1,a                    ; (moves keep the flags)
        tle     y0,a                    ; w <= 100/128: the 160's k
        move    a,x:(r7+$01)            ; k/2 (limited below 1.0)
; ---- OUT: amplitude bits/32 = (w - 1/2) OUTK ---------------------------------
        move    x:(r7+$32),a
        and     #>$7fffff,a
        sub     #>$400000,a
        move    a,x0
        move    #>$1ac8e1,y1
        mpy     x0,y1,a
        move    a,x:(r7+$02)
; ---- KNEE (page 2, slot 6: x:(r7+$3c) bits 16-23): 1 = OverEasy ---------------
        move    x:(r7+$3c),a
        and     #>$7f0000,a
        move    a1,x:(r7+$03)           ; 0 = HARD, anything else = OVER
; ---- MIX: value/128, 127 pinned to full scale ----------------------------------
        move    x:(r7+$34),a
        and     #>$7f0000,a
        move    #$7f,x0                 ; (short immediate: bits 23-16)
        cmp     x0,a
        move    #>$7fffff,x0
        teq     x0,a
        move    a,x:(r7+$06)
; ---- KEY: OFF, or T1..T8 -> that track's mean-square word on KEYBUS ------------
; t = KEY - 1; KEYBUS rewrites X:$037f68 + t every block with track t's block
; mean square, on either core, and both cores read all eight. A KEY of 0 or
; above 8 is OFF (a Part saved with another effect here can hold any byte).
        move    x:(r7+$33),a
        and     #>$7f0000,a
        asr     #$10,a,a                ; KEY 0..127
        move    a1,x1
        clr     b                       ; b = 0 BEFORE the compares
        move    x1,a
        sub     #$1,a                   ; KEY - 1
        move    #>$000001,x0
        tge     x0,b                    ; KEY >= 1: on
        move    x1,a
        sub     #$9,a                   ; KEY - 9
        move    #0,x0
        tge     x0,b                    ; KEY >= 9: off
        move    b1,x:(r7+$04)
        move    x1,a
        sub     #$1,a
        and     #$7,a                   ; t, 0..7 (when off, any word)
        move    a1,x1                   ; a1 straight out: the and left a2 stale
        move    x1,a
        add     #>$037f68,a             ; KEYBUS's mean-square word for track t
        move    a1,r1
        nop                             ; two moves between writing r1 and using it
        nop
        move    x:(r1),x0               ; the key's mean square
        move    x0,x:(r7+$05)
        move    #$1,n0                  ; (short immediate, stock's own form)
; ===========================================================================
; THE SAMPLE LOOP
; ===========================================================================
        do      n7,>msbv_dbc_end
; ---- ms: (L^2 + R^2)/2, or KEY's word ----------------------------------------------
        move    x:(r0),x0
        mpy     x0,x0,a
        move    x:(r0+n0),x0
        mac     x0,x0,a
        asr     #$1,a,a
        move    a,x1                    ; ms, limited below 1.0
        move    x:(r7+$04),b
        move    x:(r7+$05),x0
        tst     b
        move    x1,a
        tne     x0,a                    ; KEY on: the bus word
; ---- the RMS detector: S += alpha (ms - S), 48 bits ------------------------------
        move    x:(r7+$07),y0
        sub     y0,a                    ; ms - S
        move    a,x0
        move    #>$001561,y1
        mpy     x0,y1,b
        move    y0,a                    ; S, still in y0 (a0 = 0, as the load)
        move    x:(r7+$08),a0
        add     b,a                     ; S'
        move    #>$000001,x0            ; the floor: one LSB of the high word
        cmp     x0,a                    ; (-69 dB, under every threshold)
        tlt     x0,a
        move    a1,x:(r7+$07)
        move    a0,x:(r7+$08)
; ---- L = log2 S / 32 ------------------------------------------------------------------
        clb     a,b
        normf   b1,a                    ; the mantissa m in [0.5, 1)
        move    b1,x:(r7+$09)           ; the exponent, parked
        move    r4,r5
        sub     #>$400000,a
        asl     #$1,a,a                 ; u = 2 (m - 1/2)
        move    a1,x1
        asr     #$12,a,a                ; idx = bits 22..18
        move    a1,n5
        move    x1,a
        and     #>$3ffff,a
        asl     #$5,a,a                 ; frac
        move    (r5)+n5
        move    a,x0
        move    p:(r5)+,y0              ; LOG[i]
        move    p:(r5),b                ; LOG[i+1]
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a                    ; log2(m)/32
        move    x:(r7+$09),b
        asl     #$12,b,b                ; e/32
        add     b,a                     ; L
; ---- over, the knee -----------------------------------------------------------------
        move    x:(r7+$00),x0
        sub     x0,a                    ; over = L - T
        move    a,x1                    ; over
; OverEasy: d = over + W/2 clamped to [0, W], soft = d^2/(2W)
        move    #>$06a4d4,x0
        add     x0,a
        move    #0,x0
        tmi     x0,a                    ; d < 0: 0
        move    #>$0d49a8,x0
        cmp     x0,a
        tgt     x0,a                    ; d > W: W
        move    a,x0
        mpy     x0,x0,a                 ; d^2
        move    a,x0
        move    #>$4d104d,y1
        mpy     x0,y1,a
        asl     #$3,a,a                 ; d^2 / (2W)
        move    a,y0
        move    x1,a
        move    #>$06a4d4,x0
        cmp     x0,a                    ; over - W/2
        move    y0,a                    ; inside or below the knee: the curve
        tgt     x1,a                    ; above it: over itself
        move    a,y0                    ; OverEasy's oe
; HARD: max(over, 0)
        move    x1,b
        move    #0,x0
        tst     b
        tmi     x0,b
        move    b,x0                    ; HARD's oe
        move    x:(r7+$03),a
        tst     a
        move    x0,a
        tne     y0,a                    ; KNEE OVER: OverEasy's
; ---- g = -oe k/2 + OUT, clamped -------------------------------------------------------
        move    a,x0
        move    x:(r7+$01),y1
        mpy     -x0,y1,a
        move    x:(r7+$02),x0
        add     x0,a
        move    #>$c00000,x0
        cmp     x0,a
        tlt     x0,a
        move    #>$100000,x0
        cmp     x0,a
        tgt     x0,a
        move    a,x1                    ; g, amplitude bits / 32
; ---- 2^g: n = floor(32 g), the EXP mantissa 2^f / 2 -----------------------------------
        move    r4,r5
        asr     #$12,a,a                ; n
        move    a1,b
        add     #$1,b
        neg     b                       ; -(n + 1): normf's count
        move    b1,x:(r7+$09)
        move    x1,a
        and     #>$3ffff,a              ; 32 g - n, as 18 bits
        move    a1,x1
        move    x1,a
        asr     #$d,a,a                 ; idx = top 5 bits
        add     #>$000021,a
        move    a1,n5
        move    x1,a
        and     #>$1fff,a
        asl     #$a,a,a                 ; frac
        move    (r5)+n5
        move    a,x0
        move    p:(r5)+,y0              ; EXP[i]
        move    p:(r5),b                ; EXP[i+1]
        move    y0,a
        sub     a,b
        move    b,y1
        mpy     x0,y1,a
        add     y0,a                    ; 2^f / 2, in [0.5, 1]
        move    a,y1                    ; the VCA's gain mantissa
; ---- the VCA, both channels -------------------------------------------------------------
        move    x:(r7+$09),b            ; the count, a clean load
        move    x:(r0),x0
        mpy     x0,y1,a
        normf   b1,a                    ; x 2^(n+1)
        move    a,x:(r7+$0a)            ; wet L, limited
        move    x:(r0+n0),x0
        mpy     x0,y1,a
        normf   b1,a
        move    a,x:(r7+$0b)            ; wet R
; ---- MIX, per channel ---------------------------------------------------------------------
        move    x:(r7+$06),y1
        move    x:(r0),b                ; dry L
        move    x:(r7+$0a),a
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+
        move    x:(r0),b                ; dry R
        move    x:(r7+$0b),a
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+
msbv_dbc_end:
        nop
        rts
