| hooks.s -- MASHBUS for Octatrack: the detours into stock's DELAY CONTROL trig mode, which MASHUP takes
| (Robbie's MASHUP, unchanged), [MIX]'s toggle, the page's close callback and its key layer (after MOCKTRON's).

        .text
        .globl  mu_keyd, mu_ledd, mu_paneld, msb_mix, msb_closed, msb_layer, mk_fw, mk_closed, mk_layer

| ---- 0x400502c8, the trig key dispatch in DELAY CONTROL: a0 the key (0-15), d2 down (1) or up (0).
| Displaced: move.l d2,-(sp) / move.l a0,-(sp) / jsr 0x400404b0 (stock's DELAY CONTROL key).
mu_keyd:
        movel   %d2,%sp@-
        movel   %a0,%sp@-
        jsr     mu_key
        addql   #8,%sp
        jmp     0x400502d4              | the redraw, as stock goes on

| ---- 0x40044392, the trig LEDs' DELAY CONTROL pass. Displaced: move.l sp,d2 / addi.l #36,d2.
mu_ledd:
        jsr     mu_leds
        jmp     0x400444f8              | the pass's tail, as stock's case ends

| ---- 0x400451ee, the trig mode panel's DELAY CONTROL sliders. Displaced: clr.l -(sp) / pea 7.
mu_paneld:
        jsr     mu_panel
        jmp     0x400453e2              | dirty, done

| ---- 0x4007d468, the MIXER toggle ([MIX]'s handler; a key record's press: (code, edge) on the stack).
| Displaced: tst.l 0x460e7424. [MIX] with the MIXER up: MOCKTRON's page; a page up: closed. Else stock
| (NO in the MIXER reaches here too).
msb_mix:
        lea     %sp@(-56),%sp
        movem.l %d1-%d7/%a0-%a6,%sp@
        movel   %sp@(60),%sp@-          | the key's code
        jsr     msb_mix_c
        addql   #4,%sp
        movem.l %sp@,%d1-%d7/%a0-%a6
        lea     %sp@(56),%sp
        tstl    %d0
        bne.s   1f
        tstl    0x460e7424
        jmp     0x4007d46e
1:      rts

| the window's close callback (evicted by another window)
msb_closed:
        lea     %sp@(-60),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@
        jsr     msb_closed_c
        movem.l %sp@,%d0-%d7/%a0-%a6
        lea     %sp@(60),%sp
        rts

| ---- the key layer while the page is open: {next, keys, encoders, 0, marker}
        .balign 4
msb_layer:
        .long   0, MSB_KEYS, MSB_ENCS, 0, 0, -1, -1
        .macro  KEYREC code, press
        .byte   \code, 0
        .long   \press, 0, 0, 0, 0
        .word   0, 0
        .endm
MSB_KEYS:
        KEYREC  0x31, msb_key_yes       | YES: MOCKTRON's page
        KEYREC  0x32, msb_key_no        | NO: closed
        KEYREC  0x10, msb_key_trk       | TRACK 1..8: in or out of MASHUP
        KEYREC  0x11, msb_key_trk
        KEYREC  0x12, msb_key_trk
        KEYREC  0x13, msb_key_trk
        KEYREC  0x14, msb_key_trk
        KEYREC  0x15, msb_key_trk
        KEYREC  0x16, msb_key_trk
        KEYREC  0x17, msb_key_trk
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0
MSB_ENCS:
        .byte   0, 0
        .long   msb_enc_c, 0, 0, 0, 0
        .byte   1, 0
        .long   msb_enc_c, 0, 0, 0, 0
        .byte   2, 0
        .long   msb_enc_c, 0, 0, 0, 0
        .byte   3, 0
        .long   msb_enc_c, 0, 0, 0, 0
        .byte   4, 0
        .long   msb_enc_c, 0, 0, 0, 0
        .byte   5, 0
        .long   msb_enc_c, 0, 0, 0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0

| ======================================================================================
| MOCKTRON's (modules/mocktron/hooks.s, Robbie's), with YES in its key layer
| ======================================================================================
| ---- 0x4000d2e6, the frame builder, as it fetches the level page for its last
| three stock halfwords ($34..$36). Displaced: movea.l 0x80003c10,a0 (the page).
| LOAD METER's scrub is at 0x4000d310, just after.
mk_fw:
        moveal  0x80003c10,%a0
        lea     %sp@(-60),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@
        movel   %a0,%sp@-
        jsr     mk_frame
        addql   #4,%sp
        movem.l %sp@,%d0-%d7/%a0-%a6
        lea     %sp@(60),%sp
        jmp     0x4000d2ec

| the window's close callback (evicted by another window)
mk_closed:
        lea     %sp@(-60),%sp
        movem.l %d0-%d7/%a0-%a6,%sp@
        jsr     mk_closed_c
        movem.l %sp@,%d0-%d7/%a0-%a6
        lea     %sp@(60),%sp
        rts

| ---- the key layer while the page is open: {next, keys, encoders, 0, marker}
        .balign 4
mk_layer:
        .long   0, MK_KEYS, MK_ENCS, 0, 0, -1, -1
MK_KEYS:
        .byte   0x31, 0                 | YES: MASHBUS's tracks page
        .long   mk_key_yes, 0, 0, 0, 0
        .word   0, 0
        .byte   0x32, 0                 | NO
        .long   mk_key_no, 0, 0, 0, 0
        .word   0, 0
        .byte   0x38, 0                 | knob A pressed / released
        .long   mk_push_c, mk_push_c, 0, 0, 0
        .word   0, 0
        .byte   0x39, 0                 | knob B pressed / released
        .long   mk_push_c, mk_push_c, 0, 0, 0
        .word   0, 0
        .byte   0x3a, 0                 | knob C pressed / released
        .long   mk_push_c, mk_push_c, 0, 0, 0
        .word   0, 0
        .byte   0x3b, 0                 | knob D pressed / released
        .long   mk_push_c, mk_push_c, 0, 0, 0
        .word   0, 0
        .byte   0x3c, 0                 | knob E pressed / released
        .long   mk_push_c, mk_push_c, 0, 0, 0
        .word   0, 0
        .byte   0x3d, 0                 | knob F pressed / released
        .long   mk_push_c, mk_push_c, 0, 0, 0
        .word   0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
        .word   0, 0
MK_ENCS:
        .byte   0, 0
        .long   mk_enc_c, 0, 0, 0, 0
        .byte   1, 0
        .long   mk_enc_c, 0, 0, 0, 0
        .byte   2, 0
        .long   mk_enc_c, 0, 0, 0, 0
        .byte   3, 0
        .long   mk_enc_c, 0, 0, 0, 0
        .byte   4, 0
        .long   mk_enc_c, 0, 0, 0, 0
        .byte   5, 0
        .long   mk_enc_c, 0, 0, 0, 0
        .byte   0xff, 0
        .long   0, 0, 0, 0, 0
