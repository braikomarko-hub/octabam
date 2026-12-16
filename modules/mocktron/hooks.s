| hooks.s -- MOCKTRON for Octatrack: the detours, the close callback and the key layer.

        .text
        .globl  mk_fw, mk_mix, mk_closed, mk_layer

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

| ---- 0x4007d468, the MIXER toggle ([MIX]'s handler). Displaced: tst.l 0x460e7424.
| MIXER up: it closes and MOCKTRON opens; MOCKTRON: closed. Else stock.
mk_mix:
        lea     %sp@(-56),%sp
        movem.l %d1-%d7/%a0-%a6,%sp@
        jsr     mk_mix_c
        movem.l %sp@,%d1-%d7/%a0-%a6
        lea     %sp@(56),%sp
        tstl    %d0
        bne.s   1f
        tstl    0x460e7424
        jmp     0x4007d46e
1:      rts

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
