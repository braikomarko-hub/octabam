/* SPDX-License-Identifier: GPL-2.0-or-later
 * MOCKTRON's ColdFire half for MASHBUS: modules/mocktron/mocktron.c (Robbie), included by mashbus.c, with
 * these changes (code by Claude, Anthropic, for MaMarko) and nothing else:
 *   - WCREATE is declared as returning an integer: the firmware returns the window in d0, and this
 *     compiler reads a pointer result from a0 (the page would draw into a stray address);
 *   - YES on the page opens MASHBUS's tracks page (mk_key_yes, and its record in hooks.s);
 *   - mk_mix_c is called by MASHBUS's [MIX] handler, which tells [MIX] from the other keys;
 *   - five static names collide with mashbus.c's and take an mk_ prefix (clampi, nv_save, nv_load, rnd,
 *     text); FONT is mashbus.c's (the same address).
 * The original's header follows.
 *
 * MOCKTRON for Octatrack: the ColdFire half. By Robbie.
 *
 * A master stage on MAIN, after the DOCtron IMC (without its compressor): LOW CUT, LOW (a shelf at
 * 100 Hz), HIGH (a shelf at 8 kHz), DRIVE (transformer-style), GAIN and SAFETY (a soft clipper with a
 * light). The DSP half (mocktron.asm, from gen.py) runs them on core 0 at P:$2d5; this half keeps
 * the six settings, draws the page and feeds the DSP: every frame (mk_frame, from the frame builder)
 * one of two messages in halfwords $37..$3f of the level page, in turn: the filters, then the rest
 * (gen.py has the format; each carries a checksum the DSP checks). The light comes back in MAIN's read-back (mk_pubQ).
 *
 * [MIX] opens the stock MIXER; [MIX] again MOCKTRON, again closed (mk_mix_c).
 *
 * No library calls, no .bss: the state is one initialised struct.
 */
#include <stdint.h>
#include "mk_tables.h"

#define WCREATE   ((int32_t (*)(int, int, int, int, int, void *))0x4005829c)   /* the window, in d0 */
#define WDESTROY  ((void (*)(void *))0x40055db4)
#define CLEAR     ((void (*)(void *))0x40035624)
#define TEXT      ((void (*)(const void *, void *, int, int, int, const char *))0x40012bd8)
#define TWIDTH    ((int (*)(const void *, int, const char *))0x40012f30)
#define LPUSH     ((void (*)(const void *))0x40031494)
#define LPOP      ((void (*)(const void *))0x4003146c)
#define MIX_CLOSE ((void (*)(void))0x4007d274)
#define SCRDIRTY  (*(volatile int32_t *)0x46c7c72c)
#define MIXER_WIN (*(volatile int32_t *)0x460e7424)
#define FUNC_HELD (*(volatile int32_t *)0x46c7dd26)
#define TIMER     ((int (*)(uint32_t, void (*)(void)))0x40031a0c)  /* soft timer, ~8.3 ms ticks */
#define UNTIMER   ((void (*)(int))0x40031abc)
#define MAIN_BUF  ((volatile int32_t *)0x80005e60)  /* MAIN as sent: 16 x {L, R}, sample << 8 */
#define NV        ((volatile uint8_t *)0x100f85f0)   /* battery-backed RAM (CS1), 16 bytes: the settings */
#define FIG(i)    (((volatile uint8_t *)0x80005e60)[4 * (23 + (i)) + 3])  /* the DSP's light bytes */

extern const char mk_layer[];           /* hooks.s: the key layer while the page is open */
void mk_closed(void);                   /* hooks.s: the window's close callback */

enum { K_LC, K_LOW, K_HIGH, K_DRIVE, K_GAIN, K_SAFE };
static const uint8_t kmin[6] = { 0, 4, 4, 0, 4, 0 };
static const uint8_t kmax[6] = { 127, 124, 124, 127, 124, 121 };
static const uint8_t kdef[6] = { 0, 64, 64, 0, 64, 111 };      /* SAFETY -1.0 dB */

struct mk {
    int32_t v[6];                       /* the knobs, A..F */
    volatile uint16_t msg[2][2][9];     /* the two messages, twice: one sent, one being written */
    volatile int32_t cur;               /* the set being sent */
    int32_t frame, ready;
    void *win;
    int32_t layer, timer;
    volatile int32_t pk;                /* MAIN's peak since the last tick, from the frames */
    int32_t hold, hage, ticks;
    volatile int32_t lit;               /* SAFETY's light from the DSP: the frames since it was last lit */
    int32_t det[6];                     /* the detent's count at 0 dB (B, C, E) */
    int32_t push[6];                    /* knobs held down */
    int32_t last;                       /* the knob last turned: its screen shows its value for a while */
    int32_t showt;                      /* ticks left showing it */
    int32_t vu;                         /* the needle, 0..1024 */
};
struct mk mk_s = {
    { 0, 64, 64, 0, 64, 111 },
    {{{0}}}, 0,
    0, 0,
    0,
    0, -1,
    0, 0, 0, 0,
    100000,
    { 0 }, { 0 },
    5, 0, 0,
};

static int mk_clampi(int v, int lo, int hi) { return v < lo ? lo : v > hi ? hi : v; }

/* ---- the settings in battery-backed RAM ---------------------------------------------------- */
static void mk_nv_save(void)
{
    struct mk *m = &mk_s;
    int i, sum = 'M' + 'K' + 1;
    NV[0] = 'M'; NV[1] = 'K'; NV[2] = 1;
    for (i = 0; i < 6; i++) { NV[3 + i] = (uint8_t)m->v[i]; sum += m->v[i] & 255; }
    NV[9] = (uint8_t)sum;
}
static void mk_nv_load(void)
{
    struct mk *m = &mk_s;
    int i, sum = 0;
    for (i = 0; i < 9; i++) sum += NV[i];
    if (NV[0] != 'M' || NV[1] != 'K' || NV[2] != 1 || NV[9] != (uint8_t)sum)
        return;                         /* nothing saved yet (or damaged): the starting values */
    for (i = 0; i < 6; i++) m->v[i] = mk_clampi(NV[3 + i], kmin[i], kmax[i]);
}

/* ---- the messages, from the knobs (gen.py's format) ------------------------------------------ */
static void mk_commit(void)
{
    struct mk *m = &mk_s;
    int f = m->cur ^ 1, i, sum;
    volatile uint16_t *o;
    uint32_t c[5];
    c[0] = mk_klc[m->v[K_LC]]; c[1] = MK_KLO; c[2] = mk_glo[m->v[K_LOW]];
    c[3] = MK_KHI; c[4] = mk_ghi[m->v[K_HIGH]];
    o = m->msg[f][0];                   /* the filters */
    for (i = 0; i < 5; i++) o[1 + i] = (uint16_t)(c[i] >> 8);
    o[6] = (uint16_t)((c[0] & 255) << 8 | (c[1] & 255));
    o[7] = (uint16_t)((c[2] & 255) << 8 | (c[3] & 255));
    o[8] = (uint16_t)((c[4] & 255) << 8);
    for (sum = 0, i = 1; i < 9; i++) sum += o[i];
    o[0] = (uint16_t)(0x4000 | (m->v[K_LC] ? 0x100 : 0) | (sum & 255));
    {                                   /* the rest */
        const uint16_t *d = mk_dr[m->v[K_DRIVE]], *sf = mk_sf[m->v[K_SAFE]];
        o = m->msg[f][1];
        o[1] = d[0]; o[2] = d[2]; o[3] = d[3]; o[4] = d[4];
        o[5] = mk_og4[m->v[K_GAIN]];
        o[6] = m->v[K_SAFE] ? sf[0] : 0; o[7] = sf[1]; o[8] = sf[2];
        for (sum = 0, i = 1; i < 9; i++) sum += o[i];
        o[0] = (uint16_t)(0x5000 | (d[1] & 7) << 9 | (m->v[K_DRIVE] ? 0x100 : 0) | (sum & 255));
    }
    m->cur = f;                         /* one write: the frame builder sends the new set from here */
}

/* From the frame builder (hooks.s), every frame: halfwords $37..$3f of the level page being built */
void mk_frame(uint16_t *page)
{
    struct mk *m = &mk_s;
    volatile uint16_t *o = page + 0x37;
    const volatile uint16_t *p;
    int n = m->frame++ & 1, i;
    if (!m->ready) {
        mk_nv_load();                      /* the first frame: the saved settings, else the starting values */
        mk_commit();
        m->ready = 1;
    }
    {   /* SAFETY's light from the DSP (mk_pubQ): $a5, the bits, the sum */
        int b0 = FIG(0), b1 = FIG(1), b2 = FIG(2);
        if (b0 == 0xa5 && ((b0 + b1) & 255) == b2 && (b1 & 3))
            m->lit = 0;
        else if (m->lit < 100000)
            m->lit++;
        for (i = 0; i < 3; i++)
            FIG(i) = 0;                 /* stock's zeros again before the recorders read MAIN */
    }
    if (m->win) {                       /* the level readout: MAIN's peak, while the page is open */
        int32_t pk = m->pk;
        for (i = 0; i < 32; i++) {
            int32_t v = MAIN_BUF[i] >> 8;
            if (v < 0) v = -v;
            if (v > pk) pk = v;
        }
        m->pk = pk;
    }
    p = m->msg[m->cur][n];
    for (i = 0; i < 9; i++) o[i] = p[i];
}

/* ---- drawing: the window's plane, x 0..127, y 0..63 from the top ----------------------------- */
static uint8_t *mk_fb = 0;
static void *mk_surf = 0;

static void px(int x, int y)
{
    if ((unsigned)x > 127u || (unsigned)y > 63u)
        return;
    mk_fb[(x << 3) + (7 - (y >> 3))] |= (uint8_t)(1u << (y & 7));
}
static void unpx(int x, int y)
{
    if ((unsigned)x > 127u || (unsigned)y > 63u)
        return;
    mk_fb[(x << 3) + (7 - (y >> 3))] &= (uint8_t)~(1u << (y & 7));
}
static void fill(int x0, int y0, int x1, int y1)
{
    int x, y;
    for (x = x0; x <= x1; x++)
        for (y = y0; y <= y1; y++)
            px(x, y);
}
static void line(int x0, int y0, int x1, int y1)
{
    int dx = x1 > x0 ? x1 - x0 : x0 - x1, dy = y1 > y0 ? y1 - y0 : y0 - y1;
    int sx = x0 < x1 ? 1 : -1, sy = y0 < y1 ? 1 : -1, e = dx - dy;
    int n;
    for (n = 0; n < 256; n++) {         /* bounded, whatever the ends */
        int e2 = 2 * e;                 /* both tests on the error before either step */
        px(x0, y0);
        if (x0 == x1 && y0 == y1)
            break;
        if (e2 > -dy) { e -= dy; x0 += sx; }
        if (e2 < dx) { e += dx; y0 += sy; }
    }
}
static void mk_text(int x, int y, const char *s) { TEXT(FONT, mk_surf, x, 57 - y, -1, s); }

static void s_cat(char *b, const char *t) { while (*b) b++; while (*t) *b++ = *t++; *b = 0; }
static void s_itoa(char *b, int v)
{
    char t[12];
    int n = 0, neg = v < 0;
    while (*b) b++;
    if (neg) v = -v;
    do { t[n++] = (char)('0' + v % 10); v /= 10; } while (v);
    if (neg) *b++ = '-';
    while (n) *b++ = t[--n];
    *b = 0;
}
static void s_tenths(char *b, int t, int plus)     /* tenths as "+1.4", "0.0", "-12.0" */
{
    int a = t < 0 ? -t : t;
    if (t < 0) s_cat(b, "-"); else if (t > 0 && plus) s_cat(b, "+");
    s_itoa(b, a / 10);
    s_cat(b, ".");
    s_itoa(b, a % 10);
}


/* MAIN's peak (24-bit) in tenths of dBFS; -900 below about -90 */
static const uint8_t lg2q[16] = { 0, 22, 44, 63, 82, 100, 118, 134, 150, 165, 179, 193, 207, 220, 232, 244 };
static int db10_of(int32_t pk)
{
    int n = 0, f;
    if (pk < 256)
        return -900;
    while ((pk >> n) >= 2) n++;
    f = n >= 4 ? (pk >> (n - 4)) & 15 : (pk << (4 - n)) & 15;
    return (((n - 23) * 256 + lg2q[f]) * 1541) / 6553;
}

/* ---- the 1U look: a frame with screws, six small dials, a VU meter, a readout -------------------- */
static const char f3c[] = " +-./0123456789ABCDEFGHIKLMNOPRSTUVWXYZQ";     /* a 3 x 5 font; I is 1 wide */
static const uint16_t f3g[] = {0, 1488, 448, 8192, 4772, 31599, 29850, 29347, 14499, 18925, 14543, 31694,
    9383, 31727, 14831, 23530, 15083, 25166, 15211, 29391, 4815, 27470, 23533, 29847, 22109, 29257, 23549,
    23403, 11114, 4843, 23275, 14478, 9367, 31597, 11117, 24557, 23213, 9389, 29351, 26474};
static int cw(char c) { return c == 'I' ? 1 : 3; }
static int stw(const char *t) { int n = 0; for (; *t; t++) n += cw(*t) + 1; return n ? n - 1 : 0; }
static void stext(int x, int y, const char *t, int on)
{
    for (; *t; x += cw(*t) + 1, t++) {
        int i, r, k, w = cw(*t), k0 = w == 1 ? 1 : 0;
        for (i = 0; f3c[i] && f3c[i] != *t; i++) ;
        if (!f3c[i]) continue;
        for (r = 0; r < 5; r++)
            for (k = 0; k < w; k++)
                if (f3g[i] >> (r * 3 + k + k0) & 1) { if (on) px(x + k, y + r); else unpx(x + k, y + r); }
    }
}
static void sctext(int cx, int y, const char *t, int on) { stext(cx - stw(t) / 2, y, t, on); }

/* cos and sin of an angle in degrees, x 256 (screen y down: 90 points down) */
static int cosd(int d) { d %= 360; if (d < 0) d += 360; return mk_cos[d / 3]; }
static int sind(int d) { return cosd(d - 90); }
static int mk_rnd(int v) { return v >= 0 ? (v + 128) / 256 : -((-v + 128) / 256); }
static void ring(int cx, int cy, int r)
{
    int d;
    for (d = 0; d < 360; d += 9)
        px(cx + mk_rnd(r * cosd(d)), cy + mk_rnd(r * sind(d)));
}

/* a dial: a circle and its pointer */
static void dial(int cx, int cy, int r, int frac1024)
{
    int a = 135 + (270 * frac1024) / 1024;
    ring(cx, cy, r);
    line(cx, cy, cx + mk_rnd((r - 1) * cosd(a)), cy + mk_rnd((r - 1) * sind(a)));
}

/* a box with its corners cut */
static void panel(int x0, int y0, int x1, int y1)
{
    line(x0 + 1, y0, x1 - 1, y0); line(x0 + 1, y1, x1 - 1, y1);
    line(x0, y0 + 1, x0, y1 - 1); line(x1, y0 + 1, x1, y1 - 1);
}

static const char *const lab[6] = { "CUT", "LOW", "HIGH", "DRIVE", "GAIN", "CEILING" };

/* a knob's value for its screen: short, capitals */
static void scrval(char *b, int k)
{
    int v = mk_s.v[k];
    b[0] = 0;
    switch (k) {
    case K_LC:
        if (!v) { s_cat(b, "OFF"); return; }
        s_itoa(b, mk_lc_hz[v]); s_cat(b, "HZ");
        return;
    case K_DRIVE:
        if (!v) s_cat(b, "OFF"); else s_itoa(b, v);
        return;
    case K_SAFE:
        if (!v) { s_cat(b, "OFF"); return; }
        s_tenths(b, -120 + (v - 1), 0);
        return;
    default:
        s_tenths(b, (v - 64) * 2, 1);
        return;
    }
}

/* a knob's screen: its name (or, just turned, its value) and a bar of the value under it */
static void kscreen(int k, int cx, int y, int lit)
{
    struct mk *m = &mk_s;
    char b[12];
    int x0 = cx - 13, x1 = cx + 12, y1 = y + 11, on = !lit, v = m->v[k], f, bx0 = x0 + 3, bx1 = x1 - 3, x;
    int bip = k == K_LOW || k == K_HIGH || k == K_GAIN;
    if (lit)
        fill(x0 + 1, y, x1 - 1, y1), fill(x0, y + 1, x1, y1 - 1);
    else
        panel(x0, y, x1, y1);
    if (m->showt > 0 && m->last == k) scrval(b, k);
    else { b[0] = 0; s_cat(b, lab[k]); }
    sctext(cx, y + 2, b, on);
    f = bip ? ((v - 4) * 1024) / 120 : (v * 1024) / kmax[k];
    for (x = bx0; x <= bx1; x += 2) {   /* the track, dotted */
        if (on) px(x, y + 9); else unpx(x, y + 9);
    }
    {
        int e = bx0 + ((bx1 - bx0) * f) / 1024, s0 = bip ? (bx0 + bx1) / 2 : bx0, a = s0 < e ? s0 : e, z = s0 < e ? e : s0;
        for (x = a; x <= z; x++) { if (on) px(x, y + 9); else unpx(x, y + 9); }
        if (bip) { if (on) px((bx0 + bx1) / 2, y + 8); else unpx((bx0 + bx1) / 2, y + 8); }
    }
}

#define PX0 91
#define PX1 119

static void mk_draw(void)
{
    struct mk *m = &mk_s;
    int i;
    if (!m->win)
        return;
    mk_surf = (char *)m->win + 36;
    mk_fb = *(uint8_t **)((char *)mk_surf + 12);
    CLEAR(mk_surf);
    for (i = 0; i < 128 * 8; i++)       /* the whole plane: CLEAR leaves the edge columns */
        mk_fb[i] = 0;
    /* the case: a double frame and four screws */
    line(0, 0, 127, 0); line(0, 63, 127, 63); line(0, 0, 0, 63); line(127, 0, 127, 63);
    line(2, 2, 125, 2); line(2, 61, 125, 61); line(2, 2, 2, 61); line(125, 2, 125, 61);
    {
        static const uint8_t sx[4] = { 5, 122, 5, 122 }, sy[4] = { 5, 5, 58, 58 };
        for (i = 0; i < 4; i++) {
            px(sx[i] - 1, sy[i]); px(sx[i] + 1, sy[i]); px(sx[i], sy[i] - 1); px(sx[i], sy[i] + 1);
        }
    }
    mk_text(10, 3, "MOCKTRON");
    stext(PX1 + 1 - stw("MASTER STAGE"), 5, "MASTER STAGE", 1);
    /* six dials, two rows of three as the knobs, each with its screen */
    for (i = 0; i < 6; i++) {
        int v = m->v[i], cx = 21 + (i % 3) * 27, cy = 17 + (i / 3) * 23, f;
        if (i == K_LOW || i == K_HIGH || i == K_GAIN) f = ((v - 4) * 1024) / 120;
        else f = (v * 1024) / kmax[i];
        dial(cx, cy, 4, f);
        kscreen(i, cx, cy + 6, i == K_SAFE && v && m->lit < 400);
    }
    /* OUT: a VU meter on MAIN, -30 to +3 dBFS; its pivot under the window */
    panel(PX0, 13, PX1, 35);
    {
        int cx = (PX0 + PX1) / 2, py = 41, R = 24, d;
        for (i = 0; i <= 7; i++) {
            d = 243 + (i * 54) / 7;
            px(cx + mk_rnd(R * cosd(d)), py + mk_rnd(R * sind(d)));
            if (i >= 6) px(cx + mk_rnd((R - 1) * cosd(d)), py + mk_rnd((R - 1) * sind(d)));   /* the red zone, doubled */
        }
        d = 243 + (54 * m->vu) / 1024;
        for (i = R - 9; i <= R - 2; i++) {
            int x = cx + mk_rnd(i * cosd(d)), yy = py + mk_rnd(i * sind(d));
            if (x > PX0 && x < PX1 && yy > 13 && yy < 35)
                px(x, yy);
        }
        stext(PX0 + 3, 29, "OUT", 1);
    }
    /* EQ: LO CUT, LOW and HIGH's curve, 20 Hz to 20 kHz; 0 dB dotted, 1.5 dB a pixel */
    panel(PX0, 37, PX1, 58);
    stext(PX0 + 3, 39, "EQ", 1);
    {
        int x, py = 0, cz = 50;
        for (x = PX0 + 2; x <= PX1 - 2; x += 2)
            px(x, cz);
        for (x = PX0 + 2; x <= PX1 - 2; x++) {
            int j = ((x - PX0 - 2) * 63) / (PX1 - PX0 - 4);
            int hd = mk_lc_crv[m->v[K_LC]][j] + mk_lo_crv[m->v[K_LOW]][j] + mk_hi_crv[m->v[K_HIGH]][j];
            int yv = cz - (hd >= 0 ? (hd + 1) / 3 : -((-hd + 1) / 3));
            yv = mk_clampi(yv, 45, 56);
            if (x > PX0 + 2) line(x - 1, py, x, yv); else px(x, yv);
            py = yv;
        }
    }
    SCRDIRTY = 1;
}

/* the soft timer while the page is open: the needle (fast up, slow down), the light, a value's time */
void mk_tick(void)
{
    struct mk *m = &mk_s;
    int t;
    if (!m->win)
        return;
    t = ((db10_of(m->pk) + 300) * 1024) / 330;
    m->pk = 0;
    t = mk_clampi(t, 0, 1024);
    if (t > m->vu) m->vu += (t - m->vu) / 2 + 1;
    else m->vu -= (m->vu - t) / 8 + 1;
    m->vu = mk_clampi(m->vu, 0, 1024);
    if (m->showt > 0)
        m->showt--;
    mk_draw();
}

static void mk_timer_off(void)
{
    struct mk *m = &mk_s;
    if (m->timer >= 0)
        UNTIMER(m->timer);
    m->timer = -1;
}

static void mk_open(void)
{
    struct mk *m = &mk_s;
    if (!m->win) {
        m->win = (void *)WCREATE(128, 64, 0, 0, 5, (void *)mk_closed);
        if (!m->win)
            return;
    }
    if (!m->layer) {
        LPUSH(mk_layer);
        m->layer = 1;
    }
    if (m->timer < 0) {
        m->pk = m->hold = m->hage = m->ticks = m->vu = 0;
        m->timer = TIMER(4, mk_tick);
    }
    mk_draw();
}

void mk_close(void)
{
    struct mk *m = &mk_s;
    mk_timer_off();
    if (m->win)
        WDESTROY(&m->win);
    m->win = 0;
    if (m->layer) {
        m->layer = 0;
        LPOP(mk_layer);
    }
}

/* the window's close callback: evicted by another window */
void mk_closed_c(void)
{
    struct mk *m = &mk_s;
    mk_timer_off();
    m->win = 0;
    if (m->layer) {
        m->layer = 0;
        LPOP(mk_layer);
    }
}

/* the MIXER toggle (0x4007d468, [MIX]'s handler): 1 = ours, 0 = stock's */
int mk_mix_c(void)
{
    struct mk *m = &mk_s;
    if (m->win) {
        mk_close();
        return 1;
    }
    if (MIXER_WIN) {
        MIX_CLOSE();
        mk_open();
        return 1;
    }
    return 0;
}

void mk_key_no(int code, int edge)
{
    (void)code;
    if (edge == 1)
        mk_close();
}

/* YES: MASHBUS's tracks page in MOCKTRON's place */
void msb_trk_open(void);
void mk_key_yes(int code, int edge)
{
    (void)code;
    if (edge == 1) {
        mk_close();
        msb_trk_open();
    }
}

static void mk_set(int knob, int v);

/* knob pushes (keys 0x38..0x3d, A..F): press + turn takes big steps; FUNC + press: back to the start */
void mk_push_c(int code, int edge)
{
    int k = code - 0x38;
    if (k < 0 || k > 5)
        return;
    mk_s.push[k] = edge == 1;
    if (edge == 1 && FUNC_HELD)
        mk_set(k, kdef[k]);
}

/* FUNC + turn: the next snap point that way */
static const uint8_t snap_lc[] = { 0, 19, 33, 43, 51, 65, 75, 84, 94, 108, 118, 127 };   /* 30 40 50 60 80 100 120 150 200 250 300 Hz */
static const uint8_t snap_db[] = { 4, 19, 34, 49, 64, 79, 94, 109, 124 };            /* every 3 dB */
static const uint8_t snap_dr[] = { 0, 16, 32, 48, 64, 80, 96, 112, 127 };
static const uint8_t snap_sf[] = { 0, 61, 91, 101, 106, 111, 114, 118, 121 };          /* OFF -6 -3 -2 -1.5 -1 -0.7 -0.3 0 */
static int snap(int k, int v, int d)
{
    const uint8_t *p;
    int n, i;
    switch (k) {
    case K_LC: p = snap_lc; n = sizeof snap_lc; break;
    case K_DRIVE: p = snap_dr; n = sizeof snap_dr; break;
    case K_SAFE: p = snap_sf; n = sizeof snap_sf; break;
    default: p = snap_db; n = sizeof snap_db; break;
    }
    if (d > 0) {
        for (i = 0; i < n; i++) if (p[i] > v) return p[i];
    } else {
        for (i = n - 1; i >= 0; i--) if (p[i] < v) return p[i];
    }
    return v;
}

/* knob A..F (0..5) turned by delta */
void mk_enc_c(int knob, int delta)
{
    struct mk *m = &mk_s;
    int v, fast, db;
    if (knob < 0 || knob > 5 || !delta || !m->win)
        return;
    db = knob == K_LOW || knob == K_HIGH || knob == K_GAIN;
    fast = !FUNC_HELD && m->push[knob];
    v = m->v[knob];
    if (FUNC_HELD) {
        v = snap(knob, v, delta > 0 ? 1 : -1);
    } else if (fast) {                  /* multiples of 8 (the dB knobs: of 5, 1 dB) */
        int st = db ? 5 : 8, b = db ? 4 : 0;
        v = delta > 0 ? ((v - b) / st + delta) * st + b : ((v - b + st - 1) / st + delta) * st + b;
    } else if (db && v == 64) {         /* the detent at 0 dB: three clicks more to leave it */
        m->det[knob] += delta;
        if (m->det[knob] >= 3 || m->det[knob] <= -3) {
            v += m->det[knob] > 0 ? m->det[knob] - 2 : m->det[knob] + 2;
            m->det[knob] = 0;
        }
    } else {
        int nv = v + delta;
        if (db && ((v < 64 && nv > 64) || (v > 64 && nv < 64)))
            nv = 64;                    /* crossing 0 dB stops there */
        v = nv;
        m->det[knob] = 0;
    }
    mk_set(knob, v);
}

static void mk_set(int knob, int v)
{
    struct mk *m = &mk_s;
    m->last = knob;
    m->showt = 36;                      /* its value in its screen for ~1.2 s */
    m->v[knob] = mk_clampi(v, kmin[knob], kmax[knob]);
    mk_commit();
    mk_nv_save();
    mk_draw();
}
