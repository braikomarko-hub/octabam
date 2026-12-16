| hooks.s -- MASHUP for Octatrack: the detours into stock's DELAY CONTROL trig mode, which MASHUP takes.

        .text
        .globl  mu_keyd, mu_ledd, mu_paneld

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
