/* SPDX-License-Identifier: GPL-2.0-or-later
 * MASHUP for Octatrack MKII (OS 1.40C): performance repeats and effects on the trig keys. By Robbie.
 * The Digitakt's MASHUP (ClaidArremer/digitakt-mashup), moved to the Octatrack.
 *
 * MASHUP is a trig mode: FUNC + UP / DOWN, where DELAY CONTROL was. The ColdFire keeps the last 11.9 s
 * of the main mix in a ring, the live mix as the read-back brings it (after MOCKTRON, before MASHUP).
 * Held trig keys play that ring back, quantised to the 16ths as they sound; the sequencer runs on.
 * The ColdFire sends its block every frame (16 samples) to core 0, which blends it into MAIN's outputs
 * only, after the recorders' pack (mocktron.asm, mk_pubQ): out = live + g (in - live). So nothing goes
 * through MOCKTRON twice, the cue bus is untouched, and the recorders, USB and the ring keep the live mix.
 *
 *   mu_frame   the frame transfer's state 7 (usbaudio_in.s, IN off): capture, render, the block
 *   mu_key     the trig keys in MASHUP (stock's DELAY CONTROL key path, 0x400502c8)
 *   mu_leds    the trig LEDs in MASHUP (stock's DELAY CONTROL pass, 0x40044392)
 *   mu_panel   the trig mode panel (stock's DELAY CONTROL sliders, 0x400451ee)
 *
 * Keys (trig 1-8 top, 9-16 bottom):
 *   1 SCRAMBLE  2 SCRAMBLE 1/8  3 SCRAMBLE + REV  4 SCRAMBLE MIX  5 ACCEL  6 DECEL  7 ROLL  8 BACKSPIN
 *   9 1/2  10 1/4  11 1/8  12 1/16  13 1/32  14 1/8T  15 HALF-TIME  16 FLUX
 * FLUX is also the reverse: FLUX with a repeat plays it backwards, FLUX with BACKSPIN is TAPE START.
 */
#include <stdint.h>

/* ---- the firmware's (1.40C) ---- */
#define TMODE      (*(volatile int32_t *)0x460d16f0)   /* the trig mode: 5 = DELAY CONTROL, here MASHUP */
#define MIDI_MODE  (*(volatile int32_t *)0x80000012)
#define TRANSPORT  (*(volatile int32_t *)0x800065b8)   /* 1 playing */
#define MSTEP      (*(volatile uint16_t *)0x800065b4)  /* the master step now playing */
#define TEMPO24    (*(volatile int32_t *)0x8000181c)   /* BPM x 24, latched a frame */
#define MAIN_RB    ((volatile int32_t *)0x80005e60)    /* MAIN's read-back: 16 x (L, R), 24 bits on top; MASHUP
                                                        * writes MAIN as it sounds back into it (mu_main_out) */
#define SRAM_TX    ((volatile uint16_t *)0x80007880)   /* the block core 0 reads at its bank + $320 */
#define SURF       ((void *)0x400bf10a)
#define FONT       ((void *)0x400ba876)
#define RECT       ((void (*)(void *, int32_t, int32_t, int32_t, int32_t, int32_t))0x40012254)
#define PRINT      ((void (*)(void *, void *, int32_t, int32_t, int32_t, int32_t, const char *, const char *, ...))0x40013904)
#define LED_LEVEL  ((void (*)(int32_t, int32_t))0x400135b0)
#define LED_ON     ((void (*)(int32_t))0x400131a0)
#define LED_OFF    ((void (*)(int32_t))0x400131c8)

/* ---- timing (measured under the port, README) ---- */
#define LEAD_S     MU_LEAD             /* a step's sound reaches the ring this many samples after it is published */
#define AHEAD      MU_AHEAD            /* the block built now sounds beside ring time wp + AHEAD */
#ifndef MU_LEAD
#define MU_LEAD    952
#endif
#ifndef MU_AHEAD
#define MU_AHEAD   32
#endif

/* ---- the ring: 2^19 stereo frames of 16 bits, 11.9 s at 44.1 kHz (DramRegion mu_ring) ---- */
#define RN         524288
#define RMASK      (RN - 1)
extern uint32_t mu_ring[];
#define XF         64                  /* crossfades between voices, samples */
#define GSTEP      (32767 / 4)         /* the share's ramp: 4 frames */

#ifndef MU_HOST
#define RING       mu_ring
#else
extern uint32_t mu_host_ring[];
#define RING       mu_host_ring
#endif

/* ---- the keys (UI task) ---- */
enum { K_SCR = 0, K_SCR8, K_SCRREV, K_SCRMIX, K_ACC, K_DEC, K_ROLL, K_SPIN,
       K_L2, K_L4, K_L8, K_L16, K_L32, K_L8T, K_HALFT, K_FLUX };
volatile uint16_t mu_held = 0;          /* bit k: trig key k + 1 is held */
volatile int8_t mu_len = -1;            /* the length key that counts (the last pressed, 0..5), or -1 */
volatile int8_t mu_len2 = -1;           /* another length key held with it: the two alternate */

/* ---- the voices (frame interrupt) ---- */
enum { V_LIVE, V_LOOP, V_TAPE, V_RUN };
struct voice {
    int32_t type;
    uint32_t s;                         /* LOOP: the slice's start, ring time */
    int32_t l, l2, plen, o, pass;       /* its lengths (l2 alternates, 0 none), this pass's, the place, passes */
    int32_t rev, half, acc, bdir, cl;   /* backwards, half speed; ACCEL 1 DECEL 2 BOUNCE 3, its way, its length */
    uint32_t base;                      /* this pass's start, ring time */
    int32_t pi, pf, rate;               /* the read place in the pass and its fraction, the speed (65536 = 1) */
    uint32_t pos;                       /* TAPE / RUN: the ring time read, its fraction, the speed */
    int32_t frac, speed, decel, gfade;
};
struct mu {
    uint32_t wp;                        /* ring time: the next sample captured */
    uint32_t edge;                      /* the next 16th, ring time, as it sounds */
    int32_t l16;                        /* a 16th, samples */
    int32_t n16;                        /* 16ths since this configuration began */
    int32_t rolln;                      /* 16ths ROLL has played (0 until its first) */
    int32_t g16;                        /* the pattern's 16th at the edge (HALF-TIME's half bars) */
    int32_t laststep;                   /* the master step the last frame saw, -1 stopped */
    uint32_t pend;                      /* a published step's sound: its ring time */
    int32_t pendstep, havepend;
    int32_t applied;                    /* the configuration playing (0 live) */
    int32_t g;                          /* the share sent, 0..32767 */
    int32_t xf;                         /* samples left of a voice crossfade */
    int32_t left;                       /* 16ths left of a SCRAMBLE slice */
    uint32_t rnd;
    int32_t shown;                      /* the configuration the panel shows */
    int32_t frames;
    int32_t have;                       /* edge is set */
    int32_t freerun;                    /* stopped: the 16ths run on from the last, at the tempo */
    struct voice cur, old;
    uint32_t dbg_bar;                   /* ring time of the last bar's step publish (a test's) */
};
struct mu mu_s = { 0, 0, 5512, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0, 0x2545f491u, -1, 0, 0, 0,
                   { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },
                   { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 }, 0 };

/* the configuration: kind | len << 4 | rev << 8 | half << 9 | accel << 10 | scramble << 12 | sized << 15
 * | len2 << 16 (15 none) */
enum { C_LIVE, C_LOOP, C_FLUX, C_HALFTIME, C_BACKSPIN, C_SCRAMBLE };

static int32_t mu_want(void)
{
    int32_t h = mu_held, len = mu_len, len2 = mu_len2, rev = (h >> K_FLUX) & 1, half = (h >> K_HALFT) & 1;
    int32_t acc = ((h >> K_ACC) & 1) | ((h >> K_DEC) & 1) << 1;
    if (MIDI_MODE || TMODE != 5)
        return C_LIVE;
    if (h & (1 << K_SPIN))
        return C_BACKSPIN | rev << 8 | half << 9;
    if (h & 15) {
        int32_t which = (h & 1) ? 1 : (h & 2) ? 2 : (h & 4) ? 3 : 4;
        return C_SCRAMBLE | which << 12 | (len >= 0 ? 1 << 15 | len << 4 : 0);
    }
    if (len < 0 && (h & (1 << K_ROLL))) {
        len = mu_s.rolln >= 12 ? 4 : 1 + (mu_s.rolln >> 2);     /* 1/4 > 1/8 > 1/16 > 1/32, a beat each */
        len2 = -1;
    }
    if (len < 0 && acc)
        len = 1, len2 = -1;             /* ACCEL / DECEL on their own: from a 1/4 */
    if (len >= 0)
        return C_LOOP | len << 4 | rev << 8 | half << 9 | acc << 10 | (len2 >= 0 ? len2 : 15) << 16;
    if (rev)
        return C_FLUX | half << 9;
    if (half)
        return C_HALFTIME;
    return C_LIVE;
}

/* ---- the keys: stock's DELAY CONTROL key path hands every trig key here (UI task) ---- */
static void mu_lens(int32_t newlen)
{
    int32_t on = mu_held, j, n = -1;
    if (newlen >= 0)
        mu_len = (int8_t)newlen;
    else if (mu_len < 0 || !(on & (1 << (K_L2 + mu_len)))) {
        for (j = 0; j < 6; j++)
            if (on & (1 << (K_L2 + j)))
                n = j;
        mu_len = (int8_t)n;
    }
    n = -1;
    for (j = 5; j >= 0; j--)
        if ((on & (1 << (K_L2 + j))) && j != mu_len)
            n = j;
    mu_len2 = (int8_t)(mu_len >= 0 ? n : -1);
}

void mu_key(int32_t key, int32_t down)
{
    if (key < 0 || key > 15)
        return;
    if (down)
        mu_held |= (uint16_t)(1u << key);
    else
        mu_held &= (uint16_t)~(1u << key);
    mu_lens(down && key >= K_L2 && key <= K_L8T ? key - K_L2 : -1);
}

/* ---- the lights, by family: the scrambles green, the repeat shapers (ACCEL, DECEL, ROLL, BACKSPIN)
 * yellow, the lengths red (brighter as they get shorter), the time keys (HALF-TIME, FLUX) yellow;
 * held keys full ---- */
static const uint8_t mu_col[16] = { 2, 2, 2, 2, 3, 3, 3, 3, 1, 1, 1, 1, 1, 1, 3, 3 };   /* bit 0 red, bit 1 green */
static const uint8_t mu_dim[16] = { 3, 3, 3, 3, 2, 2, 2, 2, 2, 2, 4, 4, 6, 6, 3, 3 };

void mu_leds(void)
{
    int32_t k;
    for (k = 0; k < 16; k++) {
        int32_t c = mu_col[k], lv = (mu_held >> k) & 1 ? 15 : mu_dim[k];
        LED_LEVEL(2 * k, lv);
        LED_LEVEL(2 * k + 1, lv);
        if (c & 1) LED_ON(2 * k); else LED_OFF(2 * k);
        if (c & 2) LED_ON(2 * k + 1); else LED_OFF(2 * k + 1);
    }
}

/* ---- the panel: what the held keys play, and the sixteen keys ---- */
static const char *const len_name[6] = { "1/2", "1/4", "1/8", "1/16", "1/32", "1/8T" };

static void cat(char *d, const char *s)
{
    while (*d)
        d++;
    while ((*d++ = *s++))
        ;
}

static const char *const key_name[16] = { "SCRAMBLE", "SCRAMBLE 1/8", "SCRAMBLE REV", "SCRAMBLE MIX",
    "ACCEL", "DECEL", "ROLL", "BACKSPIN", "1/2", "1/4", "1/8", "1/16", "1/32", "1/8T", "HALF-TIME", "FLUX" };

static void mu_name(char *b, int32_t c)
{
    int32_t kind = c & 15, len = (c >> 4) & 15, rev = (c >> 8) & 1, half = (c >> 9) & 1, acc = (c >> 10) & 3;
    static const char *const scr[5] = { "", "SCRAMBLE", "SCRAMBLE 1/8", "SCRAMBLE REV", "SCRAMBLE MIX" };
    b[0] = 0;
    switch (kind) {
    case C_BACKSPIN: cat(b, rev ? "TAPE START" : half ? "SLOW SPIN" : "BACKSPIN"); break;
    case C_SCRAMBLE:
        cat(b, scr[(c >> 12) & 7]);
        if ((c >> 15) & 1) { cat(b, " "); cat(b, len_name[len]); }
        break;
    case C_LOOP:
        if ((mu_held >> K_ROLL) & 1 && mu_len < 0) cat(b, "ROLL ");
        cat(b, len_name[len]);
        if (((c >> 16) & 15) != 15) { cat(b, "+"); cat(b, len_name[(c >> 16) & 15]); }
        if (acc) cat(b, acc == 3 ? " BOUNCE" : acc == 1 ? " ACCEL" : " DECEL");
        if (rev) cat(b, " REV");
        if (half) cat(b, " HALF");
        break;
    case C_FLUX: cat(b, half ? "FLUX HALF" : "FLUX"); break;
    case C_HALFTIME: cat(b, "HALF-TIME"); break;
    default: {                          /* nothing plays (yet): the held keys' names */
        int32_t k;
        for (k = 0; k < 16; k++)
            if ((mu_held >> k) & 1) {
                if (b[0]) cat(b, " ");
                cat(b, key_name[k]);
            }
        break;
    }
    }
}

void mu_panel(void)
{
    char b[32];
    int32_t k, c = mu_want();
    RECT(SURF, 60, 0, 127, 24, 0);
    mu_name(b, c);
    if (b[0])
        PRINT(FONT, SURF, 62, 17, 0, 0, b, b);
    for (k = 0; k < 16; k++) {
        int32_t x = 63 + 8 * (k & 7), y = k < 8 ? 9 : 3;
        if ((mu_held >> k) & 1)
            RECT(SURF, x, y, x + 5, y + 3, 1);
        else {
            RECT(SURF, x, y, x + 5, y, 1);
            RECT(SURF, x, y + 3, x + 5, y + 3, 1);
            RECT(SURF, x, y, x, y + 3, 1);
            RECT(SURF, x + 5, y, x + 5, y + 3, 1);
        }
    }
    mu_s.shown = c;
}

/* ---- the render (frame interrupt) ---- */
static void vzero(struct voice *d)
{
    int32_t *a = (int32_t *)d, i;
    for (i = 0; i < (int32_t)(sizeof *d / 4); i++)
        a[i] = 0;
}

static void vcopy(struct voice *d, const struct voice *v)
{
    int32_t *a = (int32_t *)d, i;
    const int32_t *b = (const int32_t *)v;
    for (i = 0; i < (int32_t)(sizeof *d / 4); i++)
        a[i] = b[i];
}

static uint32_t rnd(void)
{
    mu_s.rnd = mu_s.rnd * 1664525u + 1013904223u;
    return mu_s.rnd >> 16;
}

static int32_t frames_of(int32_t len)   /* 1/2, 1/4, 1/8, 1/16, 1/32 bar; 1/8 triplet */
{
    static const int8_t mul[6] = { 8, 4, 2, 1, 0, 0 };
    int32_t f = len == 4 ? mu_s.l16 / 2 : len == 5 ? mu_s.l16 * 4 / 3 : mu_s.l16 * mul[len];
    if (f > RN / 2)
        f = RN / 2;
    return f < 4 * XF ? 4 * XF : f;
}

/* a ring sample, 16-bit, read with a linear step frac (0..65535) to the next (dir +-1) */
static void rd(uint32_t t, int32_t frac, int32_t dir, int32_t *l, int32_t *r)
{
    uint32_t a = RING[t & RMASK], b = RING[(t + (uint32_t)dir) & RMASK];
    int32_t al = (int16_t)(a >> 16), ar = (int16_t)a, bl = (int16_t)(b >> 16), br = (int16_t)b;
    *l = al + (((bl - al) * (frac >> 1)) >> 15);
    *r = ar + (((br - ar) * (frac >> 1)) >> 15);
}

#define ACC_MIN 220                     /* ACCEL's shortest pass, 5 ms */

static void pass_begin(struct voice *v)
{
    if (v->acc) {
        v->plen = v->cl;
        v->base = v->acc == 2 ? v->s + (uint32_t)v->l - (uint32_t)v->cl : v->s;   /* DECEL ends where the slice ends */
    } else {
        v->plen = v->l2 && (v->pass & 1) ? v->l2 : v->l;
        v->base = v->s;
    }
    v->o = v->pi = v->pf = 0;
}

static void next_pass(struct voice *v)
{
    v->pass++;
    switch (v->acc) {
    case 1:                             /* ACCEL: each pass 0.84 of the last */
        v->cl = (v->cl * 215) >> 8;
        if (v->cl < ACC_MIN) v->cl = ACC_MIN;
        break;
    case 2:                             /* DECEL: each 1.19 of the last, up to 4x */
        v->cl = (v->cl * 305) >> 8;
        if (v->cl > 4 * v->l) v->cl = 4 * v->l;
        break;
    case 3:                             /* BOUNCE: shorter to a buzz, back out to the length, again */
        if (!v->bdir) {
            v->cl = (v->cl * 215) >> 8;
            if (v->cl <= ACC_MIN) v->cl = ACC_MIN, v->bdir = 1;
        } else {
            v->cl = (v->cl * 305) >> 8;
            if (v->cl >= v->l) v->cl = v->l, v->bdir = 0;
        }
        break;
    default:
        break;
    }
    pass_begin(v);
}

static void loop_init(struct voice *v, uint32_t s, int32_t l)
{
    v->type = V_LOOP;
    v->s = s;
    v->l = l;
    v->cl = l;
    v->rate = v->half ? 32768 : 65536;
    pass_begin(v);
}

/* one sample of a voice */
static void voice(struct voice *v, int32_t *l, int32_t *r)
{
    switch (v->type) {
    case V_LOOP: {
        int32_t plen = v->plen, q, g, o = v->o;
        while (v->pi >= plen)
            v->pi -= plen;
        q = v->pi;
        if (v->rev)
            rd(v->base + (uint32_t)(plen - 1 - q), v->pf, -1, l, r);
        else
            rd(v->base + (uint32_t)q, v->pf, 1, l, r);
        g = o < plen - 1 - o ? o : plen - 1 - o;        /* faded at the pass's edges */
        if (q < g) g = q;
        if (plen - 1 - q < g) g = plen - 1 - q;
        if (g < XF) {
            *l = (*l * g) / XF;
            *r = (*r * g) / XF;
        }
        v->pf += v->rate;
        v->pi += v->pf >> 16;
        v->pf &= 0xffff;
        if (++o >= plen)
            next_pass(v);
        else
            v->o = o;
        return;
    }
    case V_TAPE: {                      /* forwards at speed (HALF-TIME 1/2; a tape start from 0 up) */
        int32_t sp = v->speed;
        rd(v->pos, v->frac, 1, l, r);
        if (v->gfade) {
            *l = (*l * (sp >> 1)) >> 15;
            *r = (*r * (sp >> 1)) >> 15;
        }
        v->frac += sp;
        v->pos += (uint32_t)(v->frac >> 16);
        v->frac &= 0xffff;
        v->speed -= v->decel;
        if (v->speed < 0) v->speed = 0;
        if (v->speed > 65536) v->speed = 65536;
        if ((int32_t)(mu_s.wp - 1 - v->pos) < 0)
            v->pos = mu_s.wp - 1;       /* never past the live mix the ring has */
        return;
    }
    case V_RUN: {                       /* backwards (FLUX, REVERSE's swoop, a backspin slowing) */
        int32_t sp = v->speed, g = 32767;
        if (v->gfade && sp < 16384)
            g = sp * 2;
        rd(v->pos, v->frac, -1, l, r);
        *l = (*l * g) >> 15;
        *r = (*r * g) >> 15;
        v->frac += sp;
        v->pos -= (uint32_t)(v->frac >> 16);
        v->frac &= 0xffff;
        v->speed -= v->decel;
        if (v->speed < 0) v->speed = 0;
        return;
    }
    default:
        *l = *r = 0;
        return;
    }
}

/* a SCRAMBLE slice from the last bar (sized: of the held length); its length in 16ths */
static int32_t scramble(struct voice *v, uint32_t now, int32_t which, int32_t len)
{
    int32_t l, n, j, div;
    if (which == 4 && len < 0) {
        div = 1 + (int32_t)(rnd() & 1);         /* MIX: a 16th or an 8th */
        l = mu_s.l16 * div;
    } else if (len >= 0) {
        l = frames_of(len);
        div = (l + mu_s.l16 / 2) / mu_s.l16;
        if (div < 1) div = 1;
    } else {
        div = which == 2 ? 2 : 1;
        l = mu_s.l16 * div;
    }
    n = 16 * mu_s.l16 / l;
    while (n > 1 && n * l > RN / 2)
        n--;
    if (n < 1) n = 1;
    j = (int32_t)(rnd() % (uint32_t)n);
    loop_init(v, now - (uint32_t)(n * l) + (uint32_t)(j * l), l < 4 * XF ? 4 * XF : l);
    v->rev = (which == 3 || which == 4) && rnd() % 3 == 0;
    return div;
}

/* configuration c starts at ring time now (a 16th as it sounds) */
static void start(int32_t c, uint32_t now)
{
    struct mu *m = &mu_s;
    struct voice v;
    int32_t kind = c & 15, len = (c >> 4) & 15, rev = (c >> 8) & 1, half = (c >> 9) & 1,
            acc = (c >> 10) & 3, len2 = (c >> 16) & 15;
    vzero(&v);
    switch (kind) {
    case C_LOOP: {
        int32_t l = frames_of(len), l2 = len2 != 15 ? frames_of(len2) : 0, big = l > l2 ? l : l2;
        uint32_t s = now - (uint32_t)big;
        const struct voice *p = m->cur.type == V_LOOP ? &m->cur : 0;
        if (p && (uint32_t)(now - p->s) >= (uint32_t)big)
            s = p->s;                   /* a new length repeats a part of the same slice */
        v.rev = rev;
        v.half = half;
        v.acc = acc;
        v.l2 = l2;
        loop_init(&v, s, l);
        break;
    }
    case C_SCRAMBLE:
        m->left = scramble(&v, now, (c >> 12) & 7, (c >> 15) & 1 ? len : -1);
        break;
    case C_FLUX:                        /* backwards from here, at speed (HALF: half speed) */
        v.type = V_RUN;
        v.pos = m->wp - 1;
        v.speed = half ? 32768 : 65536;
        break;
    case C_BACKSPIN:
        if (rev) {                      /* TAPE START: from a stop up to speed in a beat */
            v.type = V_TAPE;
            v.pos = m->wp - 1;
            v.decel = -(65536 / (4 * m->l16) + 1);
            v.gfade = 1;
        } else {                        /* backwards at 3x (HALF: 1.5x), slowing to a stop in a beat (two) */
            v.type = V_RUN;
            v.pos = m->wp - 1;
            v.speed = half ? 98304 : 196608;
            v.decel = v.speed / ((half ? 8 : 4) * m->l16);
            v.gfade = 1;
        }
        break;
    case C_HALFTIME:                    /* the mix from here at half speed (from what the ring has) */
        v.type = V_TAPE;
        v.pos = m->wp - (uint32_t)(2 * AHEAD);
        v.speed = 32768;
        break;
    default:
        break;
    }
    if (kind != (m->applied & 15))
        m->n16 = 0;
    if (kind == C_LIVE) {
        m->applied = 0;                 /* the share ramps down; the voice plays on under it */
        return;
    }
    if (m->cur.type != V_LIVE && m->g) {
        vcopy(&m->old, &m->cur);
        m->xf = XF;
    } else
        m->xf = 0;
    vcopy(&m->cur, &v);
    m->applied = c;
}

static void sixteenth(uint32_t now)
{
    struct mu *m = &mu_s;
    int32_t want = mu_want(), kind = m->applied & 15;
    m->n16++;
    m->g16++;
    if (want != m->applied)
        start(want, now);
    else if (kind == C_HALFTIME && !(m->g16 & 7))
        start(want, now);               /* HALF-TIME's half bar: again, in time */
    else if (kind == C_SCRAMBLE && --m->left <= 0) {
        struct voice v;
        vzero(&v);
        m->left = scramble(&v, now, (m->applied >> 12) & 7, (m->applied >> 15) & 1 ? (m->applied >> 4) & 15 : -1);
        vcopy(&m->old, &m->cur);
        vcopy(&m->cur, &v);
        m->xf = XF;
    }
    m->rolln = (mu_held >> K_ROLL) & 1 && (m->applied & 15) == C_LOOP ? m->rolln + 1 : 0;
}

/* the blocks sent, for MAIN as it sounds: the block built in frame F is blended (by core 0) into the
 * live samples the ring takes in frame F + MU_K, its share ramped from the block before's */
#ifndef MU_K
#define MU_K       2
#endif
struct sent { int16_t smp[32]; int32_t g; };
#ifdef MU_TESTOUT
uint32_t mu_test[65536] = { 1 };
#endif
static struct sent mu_sent[4] = { { { 0 }, 0 }, { { 0 }, 0 }, { { 0 }, 0 }, { { 0 }, 0 } };

/* MAIN as the outputs have it: written back into MAIN's read-back (STEM REC and the recorders read it
 * after this, where the frame's ch6 has landed before the hook) and, with CUE, into mu_out, which USB
 * reads (patches/usb-mashup.patch): whenever ch6 lands, mu_out holds a whole frame MASHUP made */
int32_t mu_out[64] = { 1 };

static void mu_main_out(void)
{
    const struct sent *b = &mu_sent[(mu_s.frames - MU_K) & 3], *p = &mu_sent[(mu_s.frames - MU_K - 1) & 3];
    int32_t i, gp = p->g, gn = b->g;
    for (i = 32; i < 64; i++)
        mu_out[i] = MAIN_RB[i];         /* CUE as it is */
    if (!gp && !gn) {
        for (i = 0; i < 32; i++)
            mu_out[i] = MAIN_RB[i];
        return;
    }
    for (i = 0; i < 32; i++) {
        int32_t g = gp + ((gn - gp) * ((i >> 1) + 1)) / 16;          /* as core 0 ramps it */
        int32_t live = MAIN_RB[i] >> 8, d = b->smp[i] - (live >> 8);
        live += ((d * (g >> 1)) >> 14) << 8;
        MAIN_RB[i] = live << 8;
        mu_out[i] = live << 8;
    }
}

void mu_frame(void)
{
    struct mu *m = &mu_s;
    volatile uint16_t *tx = SRAM_TX;
    int32_t i, t24 = TEMPO24, gt;
    uint32_t t0;
    m->frames++;
    /* the live mix into the ring */
    for (i = 0; i < 16; i++) {
        uint32_t L = (uint32_t)MAIN_RB[2 * i], R = (uint32_t)MAIN_RB[2 * i + 1];
        RING[(m->wp + (uint32_t)i) & RMASK] = (L & 0xffff0000u) | (R >> 16);
    }
    m->wp += 16;
    mu_main_out();
#ifdef MU_TESTOUT
    for (i = 0; i < 16; i++) {          /* (a test: the ring takes MAIN as it sounds instead) */
        uint32_t L = (uint32_t)MAIN_RB[2 * i], R = (uint32_t)MAIN_RB[2 * i + 1];
        mu_test[(m->wp - 16 + (uint32_t)i) & 65535] = (L & 0xffff0000u) | (R >> 16);
    }
#endif
    if (t24 < 720) t24 = 720;
    if (t24 > 7200) t24 = 7200;
    m->l16 = 15876000 / t24;            /* 44100 x 60 / (4 x BPM) */
    if (TMODE != 5 || MIDI_MODE)
        mu_held = 0, mu_len = mu_len2 = -1;     /* out of MASHUP: nothing stays held */
    /* the 16ths: a published step sounds LEAD_S samples later; stopped, they run on from the last */
    t0 = m->wp + (uint32_t)AHEAD - 16;  /* this block's first sample, ring time */
    if (TRANSPORT == 1) {
        int32_t st = MSTEP;
        if (st != m->laststep) {
            m->pend = m->wp + (uint32_t)LEAD_S;
            m->pendstep = st;
            m->havepend = 1;
            if (!(st & 15))
                m->dbg_bar = m->wp;
        }
        m->laststep = st;
        if (m->freerun)
            m->freerun = m->have = 0;
        if (m->havepend && (int32_t)(m->pend - (t0 + 16)) < 0) {
            m->edge = m->pend;          /* the step as it sounds */
            m->g16 = m->pendstep - 1;
            m->have = 1;
            m->havepend = 0;
        }
    } else {
        m->laststep = -1;
        m->havepend = 0;
        if (!m->freerun || !m->have || (int32_t)(m->edge - t0) > 4 * m->l16)
            m->edge = t0, m->have = 1;  /* stopped: 16ths of the tempo from here */
        m->freerun = 1;
        if (mu_want() != m->applied) {
            m->edge = t0;               /* stopped: changes at once */
            m->n16 = 0;
        }
    }
    if (!m->applied && !m->g && m->cur.type == V_LIVE && mu_want() == C_LIVE) {
        if (m->have && (int32_t)(m->edge - (t0 + 16)) < 0) {
            m->n16++;
            m->g16++;
            if (m->freerun) m->edge += (uint32_t)m->l16; else m->have = 0;
        }
        tx[0] = 0;
        mu_sent[m->frames & 3].g = 0;
        return;                         /* live: the block is not read */
    }
    for (i = 0; i < 16; i++) {
        int32_t l, r;
        uint32_t t = t0 + (uint32_t)i;
        if (m->have && (int32_t)(t - m->edge) >= 0) {
            sixteenth(t);
            if (m->freerun) m->edge += (uint32_t)m->l16; else m->have = 0;
        }
        voice(&m->cur, &l, &r);
        if (m->xf) {
            int32_t a, b;
            voice(&m->old, &a, &b);
            l = a + ((l - a) * (XF - m->xf)) / XF;
            r = b + ((r - b) * (XF - m->xf)) / XF;
            m->xf--;
        }
        if (l > 32767) l = 32767;
        if (l < -32768) l = -32768;
        if (r > 32767) r = 32767;
        if (r < -32768) r = -32768;
        tx[1 + 2 * i] = (uint16_t)l;
        tx[2 + 2 * i] = (uint16_t)r;
        mu_sent[m->frames & 3].smp[2 * i] = (int16_t)l;
        mu_sent[m->frames & 3].smp[2 * i + 1] = (int16_t)r;
    }
    gt = m->applied ? 32767 : 0;        /* the share: in over 4 frames, out over 4 */
    if (m->g < gt)
        m->g = m->g + GSTEP > gt ? gt : m->g + GSTEP;
    else if (m->g > gt)
        m->g = m->g - GSTEP < gt ? gt : m->g - GSTEP;
    if (!m->g && !m->applied)
        m->cur.type = V_LIVE;           /* faded out: idle */
    tx[0] = (uint16_t)m->g;
    mu_sent[m->frames & 3].g = m->g;
}
