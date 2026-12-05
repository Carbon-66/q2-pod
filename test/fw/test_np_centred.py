"""Centred Now Playing (np_centred.c): full screen on its cover's colour, with the heart, play mode, Return and More
(view_buttons) shown a moment on the art page, then faded and hidden; a tap off the art and the bar shows them again."""
import ctypes as C
import struct

import pytest

from conftest import O, ui_name
from test_nav_playing import CLASSIC, MINIMAL, MODERN, RET_REPEAT, Canvas, Now, rgba, tap, theme, ui, st  # noqa: F401 (fixtures)

DOWN, UP, ABORT = O['EVT_POINTER_DOWN'], O['EVT_POINTER_UP_BEFORE'], O['EVT_POINTER_ABORT']


class Page(Now):
    """Now Playing, its icons' view in the window, opened under theme t, Centred or not."""
    def __init__(self, fw, ui, mcl, st, t=MINIMAL, centred=1, light=0):
        theme(fw, st, t, light, NPCENTRED=centred)
        self.opacity, self.sensitive = {}, {}
        fw.mock('widget_set_opacity', lambda w, v, *_: self.opacity.__setitem__(w, v))
        fw.mock('widget_set_sensitive', lambda w, v, *_: self.sensitive.__setitem__(w, int(bool(v))))
        super().__init__(fw, ui, mcl, st, opened=False)
        self.icons = ui.widget(self.win, 'view_buttons', 0, 0, 375, 225)
        assert self.open() == 41

    def fade(self):
        """The icons' one live timer: its ms."""
        due = self.ui.due('icons_fade')
        assert len(due) == 1
        return self.ui.timers[due[0]][2]

    def shown(self):
        """Shown and taking taps, or hidden and not: this AWTK's hit test skips only insensitive widgets."""
        shown = self.ui.shown.get(self.icons, 1)
        assert self.sensitive.get(self.icons, 1) == shown
        return shown

    def run(self):
        """The fade, pass by pass, to its end: the opacities it set."""
        steps = []
        while due := self.ui.due('icons_fade'):
            self.ui.run(due[0])
            steps.append(self.opacity[self.icons])
        return steps

    def page(self, value):
        self.ui.ints[self.slide, b'value'] = value
        return self.ui.emit(self.slide, O['EVT_VALUE_CHANGED'])

    def tap(self, x, y, x1=None, y1=None):
        tap(self.ui, self.win, DOWN, x, y)
        return tap(self.ui, self.win, UP, x if x1 is None else x1, y if y1 is None else y1)

    def after(self):
        """The loop's pass after the lift: the icons_back it left, if any."""
        due = self.ui.due('icons_back')
        for t in due:
            assert self.ui.timers[t][2] == 0 and self.ui.run(t) == 0
        return len(due)


@pytest.fixture
def page(fw, ui, mcl, st):
    return Page(fw, ui, mcl, st)


def test_the_icons_show_as_the_page_opens_then_fade_and_hide(page):
    assert page.shown() == 1 and page.opacity[page.icons] == 255 and page.fade() == 2000
    assert page.run() == [255 * (10 - n) // 10 for n in range(1, 11)]  # ten steps, 50 ms apart
    assert page.shown() == 0  # hidden: no touch


def test_the_fade_steps_every_50_ms(page):
    page.ui.run(page.ui.due('icons_fade')[0])  # the hold's end hands over to the steps' timer
    assert page.fade() == 50 and page.ui.run(page.ui.due('icons_fade')[0]) == RET_REPEAT


def test_a_tap_off_the_art_and_bar_shows_them_again(page):
    page.run()
    assert page.tap(30, 250) == [0]  # beside the title: a STOP would keep a child's grab
    assert page.shown() == 0  # still hidden as the lift goes on: a heart or play mode under it takes nothing
    assert page.after() == 1 and page.shown() == 1 and page.opacity[page.icons] == 255 and page.fade() == 2000


@pytest.mark.parametrize('where', ['art', 'bar', 'drag', 'abort', 'other page'])
def test_no_tap_or_the_art_s_or_the_bar_s_leaves_them_hidden(page, where):
    """The art's tap is the full-screen art's, the bar's a seek's; a drag is a swipe."""
    page.run()
    if where == 'art':
        page.tap(16 + 80, 22 + 80)
    elif where == 'bar':
        page.tap(66 + 100, 245 + 10)
    elif where == 'drag':
        page.tap(30, 250, 30 + 40, 250)
    elif where == 'abort':
        tap(page.ui, page.win, DOWN, 30, 250)
        tap(page.ui, page.win, ABORT, 30, 250)
        tap(page.ui, page.win, UP, 30, 250)
    else:
        page.ui.ints[page.slide, b'value'] = 1
        page.tap(30, 250)
    assert page.after() == 0 and page.shown() == 0 and not page.ui.due('icons_fade')


def test_another_page_hides_them_at_once_and_the_art_s_shows_them(page):
    page.page(2)
    assert page.shown() == 0 and not page.ui.due('icons_fade')
    page.page(0)
    assert page.shown() == 1 and page.opacity[page.icons] == 255 and page.fade() == 2000


def test_a_return_mid_fade_shows_them_whole_again(page):
    for _ in range(4):
        page.ui.run(page.ui.due('icons_fade')[0])
    page.tap(30, 250)
    assert not page.ui.due('icons_fade')  # the steps' timer gone for icons_back
    assert page.after() == 1 and page.opacity[page.icons] == 255 and page.fade() == 2000


@pytest.mark.parametrize('t, centred', [(MINIMAL, 0), (MODERN, 0), (CLASSIC, 0)])
def test_the_ipod_layout_keeps_its_icons(fw, ui, mcl, st, t, centred):
    page = Page(fw, ui, mcl, st, t, centred)
    page.page(2)
    page.tap(30, 250)
    assert page.after() == 0 and page.shown() == 1 and page.icons not in page.opacity and not page.ui.due('icons_fade')


def test_the_page_gone_stops_the_fade(fw, ui, page):
    page.ui.emit(page.win, O['EVT_DESTROY'])
    assert not page.ui.due('icons_fade') and fw.fn('np_centred', C.c_int)() == 0


# The ground: the cover's main colour

class Cover:
    """img_cover's image, a 16 x 16 RGBA8888 picture: rgb, and over its first rows another, or others in turn."""
    def __init__(self, fw, ui, page, rgb, strip=None, rows=0):
        w = h = 16
        px = [[*rgb, 255]] * (w * h)
        strips = strip if strip and isinstance(strip[0], tuple) else [strip]
        for i in range(rows * w):
            px[i] = [*strips[i % len(strips)], 255]
        self.pixels = (C.c_ubyte * (w * h * 4))(*sum(px, []))
        ui.set_str(page.cover, b'image', b'file:///tmp/cover.jpg')
        def load(owner, name, bitmap, *_):
            C.c_uint.from_address(bitmap).value, C.c_uint.from_address(bitmap + 4).value = w, h
            C.c_ushort.from_address(bitmap + 14).value = 1  # RGBA8888
            return 0
        fw.mock('widget_load_image', load)
        fw.mock('bitmap_lock_buffer_for_read', lambda bm, *_: C.addressof(self.pixels))
        fw.mock('bitmap_get_line_length', lambda bm, *_: w * 4)
        fw.fn('np_centred_cover', None)()


def ground(fw):
    return fw.fn('np_ground', C.c_uint)()


def test_the_ground_is_the_cover_s_colour_darkened_its_saturation_held(fw, ui, page):
    Cover(fw, ui, page, (30, 60, 160))
    # 61 its brightest channel; the low ones raised so its saturation is 166 of 255
    assert ground(fw) == rgba(22 << 16 | 30 << 8 | 61)


def test_a_large_dark_field_outvotes_a_small_bright_strip(fw, ui, page):
    """Navy over three quarters, bright orange over a quarter: the navy's saturation's votes win."""
    Cover(fw, ui, page, (20, 40, 110), strip=(250, 140, 20), rows=4)
    r, g, b = (ground(fw) >> s & 255 for s in (0, 8, 16))
    assert b == 61 and r < g < b


@pytest.mark.parametrize('rgb', [(128, 128, 128), (20, 20, 20), (130, 120, 110)], ids=['grey', 'black', 'near grey'])
def test_a_cover_with_too_little_colour_has_its_own_grey(fw, ui, page, rgb):
    """Its average at 61 of 255: its lightness and its tint kept."""
    Cover(fw, ui, page, rgb)
    r, g, b = (v * 61 // 255 for v in rgb)
    assert ground(fw) == rgba(r << 16 | g << 8 | b)


def test_a_small_logo_on_grey_is_a_grey_cover(fw, ui, page):
    """Two bright orange samples of the 64: too little colour."""
    Cover(fw, ui, page, (128, 128, 128), strip=[(128, 128, 128)] * 4 + [(250, 140, 20)], rows=2)
    r, g, b = (ground(fw) >> s & 255 for s in (0, 8, 16))
    assert abs(r - b) < 6


def test_colour_spread_over_several_hues_counts(fw, ui, page):
    """A grey cover with a row of red, yellow, green, cyan and blue squares: no hue has enough on its own, all
    together do; the first of the hues with most wins."""
    Cover(fw, ui, page, (128, 128, 128),
          strip=[(255, 0, 0), (255, 255, 0), (0, 255, 0), (0, 255, 255), (0, 0, 255)], rows=2)
    r, g, b = (ground(fw) >> s & 255 for s in (0, 8, 16))
    assert r == g == 61 and b < 61  # yellow: two samples, as green and blue, the first hue of the three


def test_light_mode_tints_the_paper_with_it(fw, ui, mcl, st):
    page = Page(fw, ui, mcl, st, light=1)
    Cover(fw, ui, page, (30, 60, 160))
    paper = fw.fn(ui_name(fw.lib, 'flat_page'), C.c_uint)()
    full = [v * 245 // 61 for v in (22, 30, 61)]
    want = [(p * (255 - 46) + f * 46) // 255 for p, f in zip((paper >> 16 & 255, paper >> 8 & 255, paper & 255), full)]
    assert ground(fw) == rgba(want[0] << 16 | want[1] << 8 | want[2])


def test_the_ground_is_painted_under_the_page_and_the_art_s_corners(fw, ui, page):
    Cover(fw, ui, page, (30, 60, 160))
    canvas = Canvas(fw)
    fw.fn('np_centred_paint', None, C.c_void_p, C.c_void_p)(page.win, canvas.p)
    assert canvas.rects == [(0, 0, 375, 320, ground(fw))] and canvas.fill == 0xff123456  # the fill set back
    canvas = Canvas(fw)
    fw.fn('np_centred_paint', None, C.c_void_p, C.c_void_p)(page.slide, canvas.p)
    assert canvas.rects == []  # not another's


def test_no_ground_off_centred(fw, ui, mcl, st):
    page = Page(fw, ui, mcl, st, centred=0)
    Cover(fw, ui, page, (30, 60, 160))
    assert ground(fw) == 0


def test_the_volume_over_centred_s_bar_papers_it_and_its_times_in_the_ground(fw, ui, page):
    """The times sit beside the bar, as Classic's: the volume takes their boxes and the bar's rows. The bar's track
    shows what is under it, so the progress is papered over first."""
    Cover(fw, ui, page, (30, 60, 160))
    dialog = ui.widget(ui.wm, 'volume_dialog', 0, 0, 375, 320)
    vol = ui.widget(dialog, 'slider_vol', 0, 100, 375, 40)
    ui.ints[vol, b'max'], ui.ints[vol, b'value'] = 100, 40
    rounded = []
    fw.mock('canvas_fill_rounded_rect', lambda c, r, rr, color, radius, *_: rounded.append(
        (struct.unpack('<4i', C.string_at(r, 16)), C.c_uint.from_address(color).value)) or 0)
    canvas = Canvas(fw)
    fw.fn('vol_paint', None, C.c_void_p, C.c_void_p)(dialog, canvas.p)  # hides the dots: the number is the next paint's
    assert ui.shown[page.dots] == 0
    fw.fn('vol_paint', None, C.c_void_p, C.c_void_p)(dialog, canvas.p)
    assert [(t, font[1]) for t, _, font, *_ in canvas.texts] == [('40%', O['NP_CENT_PCT_PX'])]  # Classic's, a size down
    x, w1, gap = O['NP_CENT_BAR_X'], O['NP_CENT_TIME_W1'], O['NP_IPOD_TIME_GAP']
    lo, hi = ui.box(page.elapsed), ui.box(page.remain)
    assert (lo[0], lo[2], hi[0], hi[2]) == (x - gap - w1, w1, 375 - x + gap, w1)  # fitted as the page opened
    g, bar = ground(fw), (x, 245 + (20 - 4) // 2, 375 - 2 * x, 4)  # its NP_BAR_MINIMAL line
    assert {(*lo, g), (*hi, g), (*bar, g)} <= set(canvas.rects)
    assert rounded[0] == (bar, O['NP_CENT_TRACK'])
