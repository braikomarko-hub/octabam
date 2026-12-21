/* SPDX-License-Identifier: GPL-2.0-or-later
 * MASHBUS for Octatrack (OS 1.40C): the master bus. MASHUP on the tracks you choose, then MOCKTRON, on MAIN.
 * The ColdFire half; the DSP half is mashbus.asm (core 0: P:$2d5, P:$35d and P:$2ee).
 *
 * Derived from Robbie's MASHUP and MOCKTRON (ClaidArremer/octatrack-mashup, GPL-2.0-or-later): MASHUP's keys,
 * voices, LEDs and panel are his, unchanged; MOCKTRON's page, settings and messages are his (mocktron_page.c). What changed (code written by Claude, Anthropic, for MaMarko):
 *   - the ring takes the chosen tracks, each after its fader, as core 0 mixes them (STEM REC's read-back
 *     half and gain mirror), not MAIN: MASHUP replaces only those tracks, the others play on live;
 *   - core 0 takes MAIN through the bus and sends it out a frame late (mashbus.asm), so MAIN's read-back
 *     is already MAIN as it sounds: nothing to write back, and USB reads it where it always did;
 *   - the block carries the mask (mashbus.asm's header has the layout);
 *   - [MIX] twice opens MOCKTRON's page; YES there opens the tracks page (TRACK 1-8 in or out of MASHUP).
 *
 * MASHUP is a trig mode: FUNC + UP / DOWN, where DELAY CONTROL was. Held trig keys play the ring back,
 * quantised to the 16ths as they sound; the sequencer runs on.
 *
 *   mu_frame   STEM REC's frame hook (its .weak mu_frame): capture, render, the block
 *   mu_key     the trig keys in MASHUP (stock's DELAY CONTROL key path, 0x400502c8)
 *   mu_leds    the trig LEDs in MASHUP (stock's DELAY CONTROL pass, 0x40044392)
 *   mu_panel   the trig mode panel (stock's DELAY CONTROL sliders, 0x400451ee)
 *   msb_mix_c  [MIX]'s handler (0x4007d468): MIXER up -> MOCKTRON's page, a page up -> closed
 *   mk_frame   the frame builder (0x4000d2e6): MOCKTRON's message (mocktron_page.c)
 *
 * Keys (trig 1-8 top, 9-16 bottom):
 *   1 SCRAMBLE  2 SCRAMBLE 1/8  3 SCRAMBLE + REV  4 SCRAMBLE MIX  5 ACCEL  6 DECEL  7 ROLL  8 BACKSPIN
 *   9 1/2  10 1/4  11 1/8  12 1/16  13 1/32  14 1/8T  15 HALF-TIME  16 FLUX
 * FLUX is also the reverse: FLUX with a repeat plays it backwards, FLUX with BACKSPIN is TAPE START.
 *
 * No library calls, no .bss: the state is initialised data.
 */
#include <stdint.h>

/* ---- the firmware's (1.40C) ---- */
#define TMODE      (*(volatile int32_t *)0x460d16f0)   /* the trig mode: 5 = DELAY CONTROL, here MASHUP */
#define MIDI_MODE  (*(volatile int32_t *)0x80000012)
#define TRANSPORT  (*(volatile int32_t *)0x800065b8)   /* 1 playing */
#define MSTEP      (*(volatile uint16_t *)0x800065b4)  /* the master step now playing */
#define TEMPO24    (*(volatile int32_t *)0x8000181c)   /* BPM x 24, latched a frame */
#define MAIN_RB    ((volatile int32_t *)0x80005e60)    /* MAIN's read-back: 16 x (L, R), 24 bits on top; then CUE */
#define PING       (*(volatile int32_t *)0x800000e0)   /* the read-back half selector (STEM_REC.md 18.5) */
#define READBACK   ((volatile int32_t *)0x80003190)    /* track k's block: + half * 0x400 + k * 0x80 bytes */
#define MASTER_TRK (*(volatile uint8_t *)0x80000034)   /* non-zero: MASTER TRACK, MAIN is T8 alone */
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
/* the trig keys (key k + 1). MaMarko's six (MASHUP_EFFETTI_nuovi): LP DOWN, HP BUILD, WAH, GATE, ECO and
 * CRUSH in the places of SCRAMBLE, SCRAMBLE REV, ACCEL, DECEL, 1/32 and 1/8T */
enum { K_LPD = 0, K_SCR8, K_HPB, K_SCRMIX, K_WAH, K_GATE, K_ROLL, K_SPIN,
       K_L2, K_L4, K_L8, K_L16, K_ECO, K_CRUSH, K_HALFT, K_FLUX };
#define FXKEYS     (1 << K_LPD | 1 << K_HPB | 1 << K_WAH | 1 << K_GATE | 1 << K_ECO | 1 << K_CRUSH)
#define NLEN       4                   /* the length keys: 1/2, 1/4, 1/8, 1/16 */
volatile uint16_t mu_held = 0;          /* bit k: trig key k + 1 is held */
volatile int8_t mu_len = -1;            /* the length key that counts (the last pressed, 0..3), or -1 */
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

static int32_t msb_mask(void);

/* the configuration: kind | len << 4 | rev << 8 | half << 9 | accel << 10 | scramble << 12 | sized << 15
 * | len2 << 16 (15 none) */
enum { C_LIVE, C_LOOP, C_FLUX, C_HALFTIME, C_BACKSPIN, C_SCRAMBLE };

static int32_t mu_on(void)              /* MASHUP plays at all: its trig mode, tracks chosen, no MASTER TRACK */
{
    return !(MIDI_MODE || TMODE != 5 || !msb_mask() || MASTER_TRK);
}

static int32_t mu_want(void)
{
    int32_t h = mu_held & ~FXKEYS, len = mu_len, len2 = mu_len2, rev = (h >> K_FLUX) & 1, half = (h >> K_HALFT) & 1;
    int32_t acc = 0;                    /* ACCEL and DECEL are no longer keys (their code stays, unused) */
    if (!mu_on())
        return C_LIVE;                  /* MASTER TRACK: MAIN is T8 alone, MASHUP plays nothing */
    if (h & (1 << K_SPIN))
        return C_BACKSPIN | rev << 8 | half << 9;
    if (h & (1 << K_SCR8 | 1 << K_SCRMIX)) {
        int32_t which = (h & (1 << K_SCR8)) ? 2 : 4;   /* SCRAMBLE 1/8, SCRAMBLE MIX */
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
        for (j = 0; j < NLEN; j++)
            if (on & (1 << (K_L2 + j)))
                n = j;
        mu_len = (int8_t)n;
    }
    n = -1;
    for (j = NLEN - 1; j >= 0; j--)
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
    mu_lens(down && key >= K_L2 && key < K_L2 + NLEN ? key - K_L2 : -1);
}

/* ---- the lights, by family: the scrambles and the three filters green, ROLL and BACKSPIN yellow, the
 * lengths red (brighter as they get shorter), GATE and CRUSH red, ECO and the time keys (HALF-TIME, FLUX)
 * yellow; held keys full ---- */
static const uint8_t mu_col[16] = { 2, 2, 2, 2, 2, 1, 3, 3, 1, 1, 1, 1, 3, 1, 3, 3 };   /* bit 0 red, bit 1 green */
static const uint8_t mu_dim[16] = { 3, 3, 3, 3, 3, 3, 2, 2, 2, 2, 4, 4, 3, 3, 3, 3 };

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

static const char *const key_name[16] = { "LP DOWN", "SCRAMBLE 1/8", "HP BUILD", "SCRAMBLE MIX",
    "WAH", "GATE", "ROLL", "BACKSPIN", "1/2", "1/4", "1/8", "1/16", "ECO", "CRUSH", "HALF-TIME", "FLUX" };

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
    case C_LIVE:                        /* nothing of MASHUP's: the held keys' names, the six included */
    default: {                          /* nothing plays (yet): the held keys' names */
        int32_t k;
        for (k = 0; k < 16; k++)
            if ((mu_held >> k) & 1) {
                if (b[0]) cat(b, " ");
                cat(b, key_name[k]);
            }
        return;
    }
    }
    {                                   /* MASHUP plays: the six held with it, after its name */
        int32_t k;
        for (k = 0; k < 16; k++)
            if (((mu_held & FXKEYS) >> k) & 1) {
                cat(b, "+");
                cat(b, key_name[k]);
            }
    }
}

void mu_panel(void)
{
    char b[128];                        /* every key's name, spaced: 107 bytes and the NUL */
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

/* ---- the ring's source: the chosen tracks, each after its fader, as core 0 mixes them ----
 * STEM_REC.md 18.5: MAIN at hook frame f is mixed from the samples in the read-back half PING does not
 * name, as that half reads at frame f - 1. So the sum is formed one frame ahead into msb_stash and goes
 * into the ring a frame later, beside MAIN's frame: the ring keeps the timing MASHUP's constants measured
 * on MAIN. The gain is each slot's MAIN gain from STEM REC's mirror (stems_gstate + stems_gsel, 12 bytes
 * a slot: split, increment, gain, 24 bits), one a frame: the ring is MASHUP's material, not a stem. */
extern int32_t stems_gstate[];
extern int32_t stems_gsel;
static int32_t msb_stash[32] = { 1 };

static void msb_tracks(int32_t mask)
{
    const volatile int32_t *rb = READBACK + (((PING & 1) ^ 1) << 8);    /* 0x400 bytes = 0x100 longs */
    const int32_t *gs = stems_gstate + (stems_gsel >> 2);
    int32_t acc[32], i, k;
    for (i = 0; i < 32; i++)
        acc[i] = 0;
    if (MASTER_TRK)
        mask &= 0x7f;                   /* MASTER TRACK: T1..T7 feed T8, which is MAIN */
    for (k = 0; k < 8; k++) {
        int32_t g16;
        const volatile int32_t *x;
        if (!(mask & (1 << k)))
            continue;
        g16 = gs[3 * k + 2] >> 8;       /* the 24-bit gain's top 16 bits */
        if (g16 <= 0)
            continue;
        x = rb + 32 * k;                /* 16 x (L, R) longs, 24 bits on top */
        for (i = 0; i < 32; i++)
            acc[i] += ((x[i] >> 16) * g16) >> 13;    /* floor(g x / 2^21) on 24 bits, as 16 bits */
    }
    for (i = 0; i < 32; i++) {
        int32_t v = acc[i];
        msb_stash[i] = v > 32767 ? 32767 : v < -32768 ? -32768 : v;
    }
}

/* the block's tail: the mask and the mark (mashbus.asm's header) */
static void msb_block(volatile uint16_t *tx);

/* verify_mashbus's seam: while on, the block carries g and one sample held (l, r) instead of MASHUP's
 * voices. Never set on a unit. (spare: unused.) */
/* the six's words while msb_test.on: h, the flags, LP's a1, HP's a1, WAH's f, its -q/2, GATE's gain,
 * CRUSH's hold and mask, ECO's sample (L, R), then LP's a2, a3, HP's a2, a3, -k/2, each held (hw 50..95) */
struct msbt { int32_t on, g, l, r, spare, h, flags, lp1, hp1, wf, wq, gg, cn, cm, el, er, lp2, lp3, hp2, hp3, hpk; };
struct msbt msb_test = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xe666, 32767, 4, 0xfe00, 0, 0, 0, 0, 0, 0, 0 };

/* =====================================================================================================
 * The six (MaMarko's, MASHUP_EFFETTI_nuovi): LP DOWN, HP BUILD, WAH, GATE and CRUSH are core 0's F stage
 * on the chosen tracks (mashbus.asm: T = F(S), h ramps T in over S); ECO is a delay line here, its wet
 * sound sent to core 0, which adds it to MAIN. Block words (mashbus.asm's header): hw 50..81 ECO's 16 x
 * (L, R); hw 82 h at the frame's end; 83 the flags; 84 LP's a1; 85 HP's a1; 86 WAH's f; 87 WAH's -q/2;
 * 88 GATE's gain at the frame's end; 89 CRUSH's hold, samples; 90 CRUSH's mask (top 16 bits); 91, 92
 * LP's a2, a3; 93, 94 HP's a2, a3; 95 HP's -k/2.
 * ===================================================================================================== */
enum { FX_LP = 1, FX_HP = 2, FX_WAH = 4, FX_CRUSH = 8, FX_ECO = 16, FX_GATE = 32 };

/* LP DOWN and HP BUILD: 2-pole state variable filters (the topology-preserving form; fx.tmpl.asm), as a DJ
 * mixer's (Allen & Heath Xone:92's are state variable, with resonance): a1 = 1 / (1 + g (g + k)), a2 = g a1,
 * a3 = g a2, g = tan(pi fc / 44100), k = 1 / Q; Q15. LP DOWN 16 kHz to 300 Hz, Q 1.6; HP BUILD 20 Hz to
 * 1.5 kHz (Union Orbit's HPF top), Q 1.6, eased to 0.75 below 120 Hz so the bass does not swell (the Orbit's
 * HPF limits its low boost the same way), its -k/2 last; each over 32 equal steps of log fc */
static const uint16_t lp_svf[33][3] = { {4622, 10053, 21863}, {7306, 11546, 18246}, {9966, 12279, 15128}, {12490,
    12483, 12476}, {14828, 12322, 10239}, {16958, 11911, 8366}, {18877, 11335, 6807}, {20592, 10657, 5516}, {22114,
    9923, 4452}, {23458, 9166, 3581}, {24640, 8411, 2871}, {25675, 7676, 2295}, {26580, 6973, 1829}, {27370, 6310,
    1455}, {28057, 5691, 1154}, {28656, 5118, 914}, {29176, 4591, 722}, {29629, 4110, 570}, {30023, 3673, 449},
    {30366, 3277, 354}, {30665, 2920, 278}, {30925, 2599, 218}, {31152, 2311, 171}, {31350, 2053, 134}, {31523,
    1823, 105}, {31675, 1617, 83}, {31807, 1434, 65}, {31923, 1271, 51}, {32025, 1126, 40}, {32114, 997, 31},
    {32192, 882, 24}, {32261, 781, 19}, {32321, 691, 15} };
static const uint16_t hp_svf[33][4] = { {32706, 47, 0, 43691}, {32699, 53, 0, 44383}, {32692, 61, 0, 45124}, {32684,
    70, 0, 45910}, {32676, 80, 0, 46739}, {32668, 91, 0, 47606}, {32659, 105, 0, 48504}, {32650, 120, 0, 49428},
    {32641, 137, 1, 50370}, {32631, 157, 1, 51321}, {32622, 179, 1, 52272}, {32613, 205, 1, 53216}, {32603, 235, 2,
    54144}, {32594, 268, 2, 55048}, {32573, 307, 3, 55296}, {32545, 351, 4, 55296}, {32512, 401, 5, 55296}, {32475,
    459, 6, 55296}, {32432, 524, 8, 55296}, {32383, 599, 11, 55296}, {32326, 684, 14, 55296}, {32261, 782, 19,
    55296}, {32185, 893, 25, 55296}, {32099, 1019, 32, 55296}, {31999, 1162, 42, 55296}, {31884, 1326, 55, 55296},
    {31752, 1511, 72, 55296}, {31598, 1722, 94, 55296}, {31421, 1960, 122, 55296}, {31216, 2229, 159, 55296},
    {30978, 2533, 207, 55296}, {30702, 2875, 269, 55296}, {30382, 3259, 350, 55296} };
/* WAH's f = 2 sin(pi fc / 44100), 250 Hz to 2.5 kHz, over 32 equal steps of log fc */
static const uint16_t wah_tab[33] = { 1167, 1254, 1348, 1448, 1556, 1672, 1797, 1931, 2075, 2230, 2396, 2575, 2767,
    2973, 3195, 3433, 3689, 3964, 4259, 4576, 4917, 5283, 5677, 6099, 6552, 7040, 7562, 8124, 8726, 9373, 10067,
    10812, 11610 };
#define WAH_NQ2    0xe666              /* -q/2, q = 0.4 (Q 2.5), Q15 */
#define CRUSH_N    4                   /* one sample in four */
#define CRUSH_MASK 0xfe00              /* 7 bits */
#define GATE_STEP  16384               /* GATE's edges: 2 frames */

/* ECO, after the Lexicon PCM42 (and PSP 42): 2^17 stereo frames of 16 bits (DramRegion msb_echo, 3.0 s), 3/16
 * late, 0.6 back. Its return goes through a 2.5 kHz low pass, a 150 Hz high pass and a soft limit (the PCM42's
 * limiter: each repeat a little darker and rounder); the delay time wobbles +-0.6 ms at 0.5 Hz (its VCO), read
 * between samples. HOLD (the PCM42's infinite repeat): ECO held a bar, its input closes and what is in the
 * line goes round unchanged, at the delay it had, until the key is let go. The wet sound goes out at 0.8. */
#define EN         131072
#define EMASK      (EN - 1)
#define ECO_FB     19661               /* 0.6, Q15 */
#define ECO_LP     9821                /* 1 - exp(-2 pi 2500 / 44100), Q15 */
#define ECO_HP     692                 /* 1 - exp(-2 pi 150 / 44100), Q15 */
#define ECO_OUT    26214               /* 0.8, Q15 */
#define VCO_DEPTH  6774                /* 0.6 ms = 26.46 samples, Q8 */
#define VCO_STEP   190                 /* 0.5 Hz: the phase's 2^24 a cycle over 88200 samples */
extern uint32_t msb_echo[];

struct mfx {
    int32_t h;                          /* the F stage's share sent, 0..32767 */
    int32_t flags;                      /* the F stage's flags sent */
    int32_t lp_t, hp_t;                 /* frames LP DOWN, HP BUILD have been held */
    int32_t gg;                         /* GATE's gain sent */
    uint32_t last;                      /* the last 16th that sounded, ring time */
    int32_t last16;                     /* its pattern 16th */
    uint32_t ew;                        /* ECO's write place */
    uint32_t filled;                    /* ECO's samples written since the boot (the region is not cleared) */
    int32_t ein;                        /* ECO's input, 0..256 */
    int32_t zl, zr;                     /* ECO's return low pass, 8 bits of fraction */
    int32_t hl, hr;                     /* its high pass's state, 8 bits of fraction */
    int32_t vco;                        /* the VCO's phase, 0..2^24 a cycle */
    int32_t held;                       /* frames ECO's key has been held */
    int32_t hold_d;                     /* HOLD's delay, whole samples (0: no HOLD) */
};
struct mfx mfx_s = { 0, 0, 0, 0, 32767, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 };

static int32_t sat16(int32_t v)         /* clamped to 16 bits */
{
    return v > 32767 ? 32767 : v < -32768 ? -32768 : v;
}

/* a one-pole step with the state s holding 8 bits of fraction: s += (x - s) a, a in Q15; without them the
 * step rounds to 0 below a few LSB and the state sticks short of x (a DC left going round ECO's line) */
static int32_t ema8(int32_t s, int32_t x, int32_t a)
{
    int32_t d = (x << 8) - s;
    return s + ((d >> 8) * a >> 7) + ((d & 255) * a >> 15);
}

static int32_t soft(int32_t v)          /* the PCM42's limiter, roughly: v - v^3 / 3 (2 % down at a quarter scale) */
{
    int32_t c;
    v = sat16(v);
    c = (v * v >> 15) * v >> 15;
    return v - c / 3;
}

static void mfx_edge(uint32_t edge, int32_t g16)    /* a 16th passed (either 16th path of mu_frame) */
{
    mfx_s.last = edge;
    mfx_s.last16 = g16;
}

/* a table at progress q (0..8192 = 0..32 steps, 8 bits of fraction): linear between its steps */
static int32_t tab_at(const uint16_t *t, int32_t q)
{
    int32_t i = q >> 8, f = q & 255;
    if (i >= 32)
        return t[32];
    return t[i] + (((int32_t)t[i + 1] - t[i]) * f >> 8);
}

/* column j of a table of n columns at q, the same way; signed when its values are */
static int32_t svf_at(const uint16_t *t, int32_t n, int32_t j, int32_t q, int32_t sgn)
{
    int32_t i = q >> 8, f = q & 255, v0, v1;
    if (i >= 32)
        i = 32, f = 0;
    v0 = sgn ? (int16_t)t[n * i + j] : t[n * i + j];
    if (!f)
        return v0;
    v1 = sgn ? (int16_t)t[n * (i + 1) + j] : t[n * (i + 1) + j];
    return v0 + ((v1 - v0) * f >> 8);
}

/* the place in this 16th at ring time t, 0..255 (the 16ths run on while stopped) */
static int32_t mfx_phase(uint32_t t)
{
    int32_t l16 = mu_s.l16, d = (int32_t)(t - mfx_s.last);
    if (l16 < 1)
        l16 = 1;
    if (d < 0)
        d = 0;
    d %= l16;
    return (d << 8) / l16;              /* d < l16 <= 22050: no overflow */
}

static void mfx_eco(volatile uint16_t *tx, int32_t held, int32_t *on)
{
    struct mfx *f = &mfx_s;
    int32_t i, d = 3 * mu_s.l16, peak = 0, hold;
    if (d > EN - 64)
        d = EN - 64;
    f->held = held ? (f->held < 100000 ? f->held + 1 : f->held) : 0;
    hold = held && f->held > mu_s.l16;  /* a bar = l16 frames */
    if (!hold)
        f->hold_d = 0;
    for (i = 0; i < 16; i++) {
        int32_t yl = 0, yr = 0, xl, xr, vl, vr, dq, di, fr, v;
        uint32_t a0, a1;
        v = f->vco >> 8;                /* a triangle, -32768..32767 */
        v = v < 32768 ? v * 2 - 32768 : (65535 - v) * 2 - 32768;
        if (!hold)                      /* HOLD stops the VCO: let go, the read goes on from where it froze */
            f->vco = (f->vco + VCO_STEP) & 0xffffff;
        dq = (d << 8) + (v * VCO_DEPTH >> 15);
        if (hold) {
            if (!f->hold_d)
                f->hold_d = (dq + 128) >> 8;  /* HOLD keeps the delay it starts on, whole */
            dq = f->hold_d << 8;
        }
        di = dq >> 8;
        fr = dq & 255;
        if (f->filled >= (uint32_t)(di + 2)) {
            a0 = msb_echo[(f->ew - (uint32_t)di) & EMASK];
            a1 = msb_echo[(f->ew - (uint32_t)di - 1) & EMASK];
            yl = (int16_t)(a0 >> 16) + ((((int16_t)(a1 >> 16)) - (int16_t)(a0 >> 16)) * fr >> 8);
            yr = (int16_t)a0 + ((((int16_t)a1) - (int16_t)a0) * fr >> 8);
        }
        f->ein += held && !hold ? 4 : -4;
        if (f->ein > 256) f->ein = 256;
        if (f->ein < 0) f->ein = 0;
        if (hold) {                     /* round and round, as it is */
            vl = yl;
            vr = yr;
        } else {
            f->zl = ema8(f->zl, yl, ECO_LP);
            f->zr = ema8(f->zr, yr, ECO_LP);
            f->hl = ema8(f->hl, f->zl >> 8, ECO_HP);
            f->hr = ema8(f->hr, f->zr >> 8, ECO_HP);
            xl = (msb_stash[2 * i] * f->ein) >> 8;
            xr = (msb_stash[2 * i + 1] * f->ein) >> 8;
            vl = sat16(xl + (soft((f->zl - f->hl) >> 8) * ECO_FB >> 15));
            vr = sat16(xr + (soft((f->zr - f->hr) >> 8) * ECO_FB >> 15));
        }
        msb_echo[f->ew & EMASK] = (uint32_t)vl << 16 | ((uint32_t)vr & 0xffffu);
        f->ew++;
        if (f->filled < EN)
            f->filled++;
        tx[50 + 2 * i] = (uint16_t)(yl * ECO_OUT >> 15);
        tx[51 + 2 * i] = (uint16_t)(yr * ECO_OUT >> 15);
        if (yl > peak) peak = yl;
        if (-yl > peak) peak = -yl;
        if (yr > peak) peak = yr;
        if (-yr > peak) peak = -yr;
    }
    *on = held || f->ein || peak > 4;   /* the tail plays out; below 5 LSB it stops */
}

/* each frame, after MASHUP's block: the six's words */
static void mfx_frame(volatile uint16_t *tx, uint32_t t0)
{
    struct mfx *f = &mfx_s;
    int32_t on = mu_on(), h = on ? mu_held & FXKEYS : 0, now = 0, ht, eco, l16 = mu_s.l16, q, ph;
    uint32_t te = t0 + 16;              /* the frame's end, ring time */
    if (l16 < 1)
        l16 = 1;
    if (h & (1 << K_LPD)) now |= FX_LP;
    if (h & (1 << K_HPB)) now |= FX_HP;
    if (h & (1 << K_WAH)) now |= FX_WAH;
    if (h & (1 << K_CRUSH)) now |= FX_CRUSH;
    if (h & (1 << K_GATE)) now |= FX_GATE;
    /* The flags core 0 runs change only on a frame whose h is 0 at both ends: another set of the six held
     * (a key pressed or let go) ramps the old set out over 4 frames, then the new one in over 4, through
     * the dry sound, so no filter appears, vanishes or restarts while it sounds. */
    if (f->flags != now) {
        if (!f->h)
            f->flags = now;             /* h was 0 at the last frame's end: switch, h stays 0 this frame */
        ht = 0;
    } else
        ht = now ? 32767 : 0;           /* the F stage's share: in over 4 frames, out over 4 */
    if (f->h < ht)
        f->h = f->h + GSTEP > ht ? ht : f->h + GSTEP;
    else if (f->h > ht)
        f->h = f->h - GSTEP < ht ? ht : f->h - GSTEP;
    /* the sweeps run while their key is held, hold while the set ramps out, start again with the next */
    if (!(f->flags & FX_LP))
        f->lp_t = 0;
    else if ((now & FX_LP) && f->lp_t < 100000)  /* capped: q stays in 32 bits */
        f->lp_t++;
    if (!(f->flags & FX_HP))
        f->hp_t = 0;
    else if ((now & FX_HP) && f->hp_t < 100000)
        f->hp_t++;
    /* GATE: the first half of each 16th sounds; the edges over 2 frames */
    ph = mfx_phase(te);
    q = (f->flags & FX_GATE) && ph >= 128 ? 0 : 32767;
    if (f->gg < q)
        f->gg = f->gg + GATE_STEP > q ? q : f->gg + GATE_STEP;
    else if (f->gg > q)
        f->gg = f->gg - GATE_STEP < q ? q : f->gg - GATE_STEP;
    mfx_eco(tx, (h >> K_ECO) & 1, &eco);
    tx[82] = (uint16_t)f->h;
    tx[83] = (uint16_t)(f->flags | (eco ? FX_ECO : 0));
    q = f->lp_t * 8192 / (2 * l16);     /* LP DOWN: 2 bars (a bar = 16 x l16 samples = l16 frames) */
    if (q > 8192)
        q = 8192;
    tx[84] = (uint16_t)svf_at(&lp_svf[0][0], 3, 0, q, 0);
    tx[91] = (uint16_t)svf_at(&lp_svf[0][0], 3, 1, q, 0);
    tx[92] = (uint16_t)svf_at(&lp_svf[0][0], 3, 2, q, 0);
    q = f->hp_t * 8192 / (2 * l16);     /* HP BUILD: 2 bars */
    if (q > 8192)
        q = 8192;
    tx[85] = (uint16_t)svf_at(&hp_svf[0][0], 4, 0, q, 0);
    tx[93] = (uint16_t)svf_at(&hp_svf[0][0], 4, 1, q, 0);
    tx[94] = (uint16_t)svf_at(&hp_svf[0][0], 4, 2, q, 0);
    tx[95] = (uint16_t)svf_at(&hp_svf[0][0], 4, 3, q, 1);
    q = ((f->last16 & 1) << 8) + ph;    /* WAH: a triangle over each 1/8, closed at its start */
    q = q < 256 ? q * 32 : (511 - q) * 32;
    tx[86] = (uint16_t)tab_at(wah_tab, q);
    tx[87] = WAH_NQ2;
    tx[88] = (uint16_t)f->gg;
    tx[89] = CRUSH_N;
    tx[90] = CRUSH_MASK;
}

/* the gate's seam: the six's words as msb_test holds them (verify_mashbus) */
static void mfx_test(volatile uint16_t *tx)
{
    struct msbt *t = &msb_test;
    int32_t i;
    for (i = 0; i < 16; i++) {
        tx[50 + 2 * i] = (uint16_t)t->el;
        tx[51 + 2 * i] = (uint16_t)t->er;
    }
    tx[82] = (uint16_t)t->h;
    tx[83] = (uint16_t)t->flags;
    tx[84] = (uint16_t)t->lp1;
    tx[85] = (uint16_t)t->hp1;
    tx[91] = (uint16_t)t->lp2;
    tx[92] = (uint16_t)t->lp3;
    tx[93] = (uint16_t)t->hp2;
    tx[94] = (uint16_t)t->hp3;
    tx[95] = (uint16_t)t->hpk;
    tx[86] = (uint16_t)t->wf;
    tx[87] = (uint16_t)t->wq;
    tx[88] = (uint16_t)t->gg;
    tx[89] = (uint16_t)t->cn;
    tx[90] = (uint16_t)t->cm;
}

void mu_frame(void)
{
    struct mu *m = &mu_s;
    volatile uint16_t *tx = SRAM_TX;
    int32_t i, t24 = TEMPO24, gt;
    uint32_t t0;
    m->frames++;
    /* the chosen tracks into the ring, a frame after they were read (beside MAIN's frame) */
    for (i = 0; i < 16; i++)
        RING[(m->wp + (uint32_t)i) & RMASK] = (uint32_t)msb_stash[2 * i] << 16 | ((uint32_t)msb_stash[2 * i + 1] & 0xffffu);
    m->wp += 16;
    msb_tracks(msb_mask());
    msb_block(tx);
    if (msb_test.on) {                  /* the gate's block (verify_mashbus): g and one sample, held */
        for (i = 0; i < 16; i++) {
            tx[1 + 2 * i] = (uint16_t)msb_test.l;
            tx[2 + 2 * i] = (uint16_t)msb_test.r;
        }
        tx[0] = (uint16_t)msb_test.g;
        mfx_test(tx);
        return;
    }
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
            mfx_edge(m->edge, m->g16 + 1);
            m->n16++;
            m->g16++;
            if (m->freerun) m->edge += (uint32_t)m->l16; else m->have = 0;
        }
        tx[0] = 0;
        mfx_frame(tx, t0);
        return;                         /* MASHUP live: core 0 reads the tail and the six's words */
    }
    for (i = 0; i < 16; i++) {
        int32_t l, r;
        uint32_t t = t0 + (uint32_t)i;
        if (m->have && (int32_t)(t - m->edge) >= 0) {
            mfx_edge(m->edge, m->g16 + 1);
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
    }
    gt = m->applied ? 32767 : 0;        /* the share: in over 4 frames, out over 4 */
    if (m->g < gt)
        m->g = m->g + GSTEP > gt ? gt : m->g + GSTEP;
    else if (m->g > gt)
        m->g = m->g - GSTEP < gt ? gt : m->g - GSTEP;
    if (!m->g && !m->applied)
        m->cur.type = V_LIVE;           /* faded out: idle */
    tx[0] = (uint16_t)m->g;
    mfx_frame(tx, t0);
}

/* =====================================================================================================
 * MOCKTRON (its page, settings and messages: mocktron_page.c) and the tracks page (YES on MOCKTRON's page).
 * ===================================================================================================== */
#include "mocktron_page.c"

#define WFRAME    ((void (*)(void *))0x40056f4c)
#define INVERT    ((void (*)(void *, int, int, int, int, int))0x40012254)   /* (surface, x1, y1, x2, y2, 1 set / 0 clear) */
#define NV_TRK    ((volatile uint8_t *)0x100f8600)   /* battery-backed RAM (CS1): 'T', the tracks, their sum */
#define WIN_W     116

extern const char msb_layer[];          /* hooks.s: the key layer while the tracks page is open */
void msb_closed(void);                  /* hooks.s: the window's close callback */

struct msb {
    int32_t mask;                       /* the tracks MASHUP replaces, bit k = track k + 1 */
    int32_t ready;
    void *win;
    int32_t layer;
    int32_t timer;                      /* the redraw's soft timer, or -1 */
};
struct msb msb_s = { 0xff, 0, 0, 0, -1 };

static int32_t msb_mask(void) { return msb_s.mask & 0xff; }

/* ---- the tracks, kept over a power-off: 'T', the mask, the low byte of their sum ---- */
static void nv_save(void)
{
    NV_TRK[0] = 'T';
    NV_TRK[1] = (uint8_t)msb_s.mask;
    NV_TRK[2] = (uint8_t)('T' + (msb_s.mask & 0xff));
}
static void nv_load(void)
{
    if (NV_TRK[0] != 'T' || NV_TRK[2] != (uint8_t)('T' + NV_TRK[1]))
        return;                         /* nothing saved yet (or damaged): every track */
    msb_s.mask = NV_TRK[1];
}

/* the block's tail, every frame (mashbus.asm's header): hw 33 the mask, 49 the mark */
static void msb_block(volatile uint16_t *tx)
{
    struct msb *m = &msb_s;
    if (!m->ready) {
        nv_load();
        m->ready = 1;
    }
    tx[33] = (uint16_t)(m->mask & 0xff);
    tx[49] = 0x4d42;                    /* 'MB': the block is ours (core 0 ignores SRAM as the boot left it) */
}

/* ---- the tracks page: the stock primitives on the window's surface (the window + 36), as FILLER's window
 * draws: a 116 x 64 window framed by WFRAME, y counted from the bottom */
static void *msb_surf = 0;

static void text(int x, int y, const char *s) { TEXT(FONT, msb_surf, x, y, -1, s); }

static void msb_draw(void)
{
    struct msb *m = &msb_s;
    int i;
    char b[2];
    if (!m->win)
        return;
    msb_surf = (char *)m->win + 36;
    CLEAR(msb_surf);
    text(4, 52, "MASHUP TRACKS");
    b[1] = 0;
    for (i = 0; i < 8; i++) {
        int x = 6 + 13 * i;
        b[0] = (char)('1' + i);
        text(x + 2, 34, b);
        INVERT(msb_surf, x, 20, x + 9, 30, 1);
        if (!((m->mask >> i) & 1))
            INVERT(msb_surf, x + 1, 21, x + 8, 29, 0);   /* not taken: its inside cleared */
    }
    text(4, 4, "YES MOCKTRON  NO EXIT");
    SCRDIRTY = 1;
}

/* the soft timer while the page is open: the window's plane is drawn again (as MOCKTRON's page is) */
void msb_tick(void)
{
    if (msb_s.win)
        msb_draw();                     /* the timer is stopped by the close, never from here (UNTIMER) */
}

static void msb_timer_off(void)
{
    struct msb *m = &msb_s;
    if (m->timer >= 0)
        UNTIMER(m->timer);
    m->timer = -1;
}

void msb_trk_open(void)
{
    struct msb *m = &msb_s;
    if (!m->win) {
        m->win = (void *)WCREATE(WIN_W, 64, 0, 0, 5, (void *)msb_closed);
        if (!m->win)
            return;
        WFRAME(m->win);
    }
    if (!m->layer) {
        LPUSH(msb_layer);
        m->layer = 1;
    }
    if (m->timer < 0)
        m->timer = TIMER(4, msb_tick);
    msb_draw();
}

static void msb_close(void)
{
    struct msb *m = &msb_s;
    msb_timer_off();
    if (m->win)
        WDESTROY(&m->win);
    m->win = 0;
    if (m->layer) {
        m->layer = 0;
        LPOP(msb_layer);
    }
}

/* the window's close callback: evicted by another window (not the timer's context) */
void msb_closed_c(void)
{
    struct msb *m = &msb_s;
    msb_timer_off();
    m->win = 0;
    if (m->layer) {
        m->layer = 0;
        LPOP(msb_layer);
    }
}

/* the MIXER toggle (0x4007d468), called with the key's code as any key record's press handler is:
 * 1 = ours, 0 = stock's. [MIX] (0x30): MOCKTRON's toggle (MIXER up: MOCKTRON; MOCKTRON up: closed); the
 * tracks page up: closed. Another key reaching it (NO in the MIXER): stock's, which closes the MIXER. */
int msb_mix_c(int code)
{
    if (msb_s.win) {
        msb_close();
        return 1;
    }
    if (code != 0x30)
        return 0;
    return mk_mix_c();
}

/* NO: closed. YES: MOCKTRON's page again. Key handlers: (code, edge), edge 1 = press */
void msb_key_no(int code, int edge)
{
    (void)code;
    if (edge == 1)
        msb_close();
}
void msb_key_yes(int code, int edge)
{
    (void)code;
    if (edge == 1) {
        msb_close();
        mk_open();
    }
}
/* TRACK 1..8 (0x10..0x17): in or out of MASHUP */
void msb_key_trk(int code, int edge)
{
    int k = code - 0x10;
    if (edge != 1 || k < 0 || k > 7)
        return;
    msb_s.mask ^= 1 << k;
    nv_save();
    msb_draw();
}

/* the encoders while the tracks page is open: nothing (the page has no knobs; nothing under it turns) */
void msb_enc_c(int k, int delta)
{
    (void)k;
    (void)delta;
}
