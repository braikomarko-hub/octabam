; ---------------------------------------------------------------------------
; CLASS D -- a class-D VCA: a pulse-width modulator whose carrier is a note.
;
; GENERATED (do not edit) from classd.tmpl.asm by generate_asm.py (constants from
; manifest.py). Edit the template, then: python3 modules/classd/generate_asm.py
;
; Insert contract: frames in place at x:(r0) (L, R interleaved), knobs from
; r6, state in this instance's r7 block.
;
;   ph  += inc                        the carrier's phase, -1..1 a cycle (wraps)
;   tri  = 2 |ph| - 1                 the triangle
;   xd   = limit(x 16 DRV)            DRIV: clipped flat past full scale
;   c1   = limit(K (xd - tri))        two comparators, band-limited: the part of
;   c2   = -limit(K (-xd - tri))      the sample xd is above the triangle (and above
;                                     the triangle upside down)
;   pwm  = (c1 + c2)/2 + OSC (c1 - c2)/2
;   wet  = LEVL pwm                   the VCA
;   s   += g (wet - s)                TONE, one pole
;   out  = dry + MIX (s - dry)
; (c1 + c2)/2 is the three-level pulse train of a filterless ("BD") class-D stage:
; its mean over a carrier cycle is xd, and with no input c1 = -c2 and it is exactly
; 0 (c2 is taken through the same limit as c1, on the negated sum, so the two
; round alike). (c1 - c2)/2 is what a two-level stage adds, the idle square at the carrier;
; OSC lets it through, and at OSC 127 the sum is c1, the two-level stage itself.
; |pwm| never passes 1.
; K = 1/inc, held to 64: Kq = K/64 = (1/64)/inc, and c = (d/2 Kq) << 7, d/2 from
; xd/2 and tri/2.
; FREQ 127 is the carrier where an amplifier has it, out of hearing: the modulator
; and the filter after it give back xd, so wet = LEVL xd.
;
; ---- r7 slots ---------------------------------------------------------------
; per block: $00 inc  $01 Kq  $02 DRV/16  $03 LEVL  $04 OSC  $05 g  $06 MIX
; persistent, zeroed at init: $07 ph  $08 s L  $09 s R
; per block: $0b FREQ - 127 (0: the carrier out of hearing)
; per sample scratch: $0a c1
;
; Every mpy and mac is x0,y1 or x0,x0 (the signed encodings). Each Tcc reads
; the cmp or tst directly above it. No branch in the sample loop.
; ---------------------------------------------------------------------------

init:
        clr     a
        move    a,x:(r7+$07)            ; the carrier at its zero crossing
        move    a,x:(r7+$08)            ; the filters, empty
        move    a,x:(r7+$09)
        rts

proc:
; ===========================================================================
; PER BLOCK
; ===========================================================================
; ---- LEVL: x = knob/127 ------------------------------------------------------
        move    x:(r6+$0),a
        and     #>$7fffff,a
        move    a,x0
        move    #>$010204,y1
        mac     x0,y1,a
        move    a,x:(r7+$03)
; ---- DRIV: DRV/16 = 1/16 + w^2 15/16 (unity .. x16) ----------------------------
        move    x:(r6+$1),a
        and     #>$7fffff,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$780000,y1
        mpy     x0,y1,a
        add     #>$080000,a
        move    a,x:(r7+$02)
; ---- FREQ: inc = inc(127) semi^(127 - n), n the knob's note --------------------
        move    x:(r6+$2),a
        and     #>$7f0000,a
        asr     #$10,a,a                ; n
        move    a1,x1
        move    x1,a
        sub     #>$00007f,a
        move    a1,x:(r7+$0b)           ; n - 127
        move    #>$000080,a
        sub     x1,a                    ; 128 - n passes, 1..128
        move    #>$4d2598,x0
        move    #>$78d0e0,y1
        do      a,>cdfrq
        mpy     x0,y1,a
        move    a,x0
cdfrq:
        move    x0,x:(r7+$00)           ; inc
; ---- Kq = (1/64)/inc, just under 1 when inc <= 1/64 (below 344 Hz) --------------
        move    x0,a
        sub     #>$000001,a
        move    a,y1                    ; inc less a bit: the capped dividend
        move    #>$020000,a
        cmp     x0,a                    ; 1/64 - inc
        tge     y1,a
        andi    #$fe,ccr                ; y1 = a1 / x0 (DISTORX's dtx_div, inline)
        do      #$18,>cddiv
        div     x0,a
cddiv:
        move    a0,y1
        move    y1,x:(r7+$01)           ; Kq
; ---- TONE: g = G0 + w^2 G1 --------------------------------------------------------
        move    x:(r6+$3),a
        and     #>$7fffff,a
        move    a,x0
        mpy     x0,x0,a
        move    a,x0
        move    #>$7d70a4,y1
        mpy     x0,y1,a
        add     #>$008312,a
        move    a,x:(r7+$05)
; ---- OSC: knob/127 ------------------------------------------------------------------
        move    x:(r6+$4),a
        and     #>$7fffff,a
        move    a,x0
        move    #>$010204,y1
        mac     x0,y1,a
        move    a,x:(r7+$04)
; ---- MIX: knob/127 --------------------------------------------------------------------
        move    x:(r6+$5),a
        and     #>$7fffff,a
        move    a,x0
        move    #>$010204,y1
        mac     x0,y1,a
        move    a,x:(r7+$06)
; ===========================================================================
; THE SAMPLE LOOP
; ===========================================================================
        do      n7,>cdend
; ---- the carrier ------------------------------------------------------------------------
        move    x:(r7+$07),a
        move    x:(r7+$00),x0
        add     x0,a
        move    a1,x:(r7+$07)           ; a1 straight out: the phase wraps
        move    x:(r7+$07),a            ; a clean load of the wrapped word
        abs     a
        asl     #$1,a,a
        add     #>$800000,a             ; 2 |ph| - 1
        move    a,x0                    ; tri, limited
        move    x0,a
        asr     #$1,a,a
        move    a,y0                    ; tri/2
        lua     (r7+$08),r1             ; the two filters' states
; ---- a channel -------------------------------------------------------------------------------
        do      #$2,>cdchn
        move    x:(r0),x0
        move    x:(r7+$02),y1
        mpy     x0,y1,a
        asl     #$4,a,a
        move    a,x1                    ; xd, clipped
        move    x1,a
        asr     #$1,a,a
        sub     y0,a                    ; (xd - tri)/2
        move    a,x0
        move    x:(r7+$01),y1
        mpy     x0,y1,a
        asl     #$7,a,a
        move    a,x:(r7+$0a)            ; c1, limited
        move    x1,a
        asr     #$1,a,a
        add     y0,a
        neg     a                       ; -(xd + tri)/2
        move    a,x0
        mpy     x0,y1,a
        asl     #$7,a,a
        move    a,x0                    ; -c2, limited
        move    x:(r7+$0a),a
        add     x0,a
        asr     #$1,a,a                 ; (c1 - c2)/2
        move    x:(r7+$0a),b
        sub     x0,b
        asr     #$1,b,b                 ; (c1 + c2)/2
        move    a,x0
        move    x:(r7+$04),y1
        mac     x0,y1,b                 ; + OSC (c1 - c2)/2
        move    x:(r7+$0b),a
        tst     a
        teq     x1,b                    ; FREQ 127: xd itself
        move    b,x0
        move    x:(r7+$03),y1
        mpy     x0,y1,a                 ; wet (LEVL)
        move    a,x0
        move    x0,a
        move    x:(r1),b                ; s
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        move    x:(r7+$05),y1
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x1                    ; s', limited
        move    x1,x:(r1)+
        move    x1,a
        move    x:(r0),b                ; dry
        sub     b,a
        asr     #$1,a,a
        move    a,x0
        move    x:(r7+$06),y1
        mpy     x0,y1,a
        asl     #$1,a,a
        add     b,a
        move    a,x:(r0)+
cdchn:
        nop
cdend:
        nop
        rts
