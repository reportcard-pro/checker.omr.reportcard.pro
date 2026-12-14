import pytest

from src.core import ImageInstanceOps
from src.defaults.config import CONFIG_DEFAULTS

PAGE_THRESHOLD = 200.0
BLANK_ROW = [229.2, 225.2, 228.0, 225.0]
GREY_MARK_ROW = [229.2, 225.2, 180.6, 225.0]
DARKENED_BLANK_ROWS = [
    [203.6, 200.5, 201.4, 200.2],
    [198.8, 200.5, 196.5, 198.4],
    [201.1, 200.2, 200.8, 198.3],
    [198.2, 197.9, 197.1, 196.8],
]


@pytest.fixture
def ops():
    return ImageInstanceOps(CONFIG_DEFAULTS)


def read_block(ops, strips, bubble_threshold=1.0):
    ranges = [(0, len(strips))]
    paper_levels = ops.get_paper_levels(strips, ranges)
    marks = []
    for strip, paper_level in zip(strips, paper_levels):
        readable_vals, fallback_thr = ops.read_strip_against_paper(
            strip, paper_level, PAGE_THRESHOLD
        )
        no_outliers = max(strip) - min(strip) < 30
        threshold = ops.get_local_threshold(readable_vals, fallback_thr, no_outliers)
        marks.append([value < threshold * bubble_threshold for value in strip])
    marks = ops.drop_marks_near_option_baselines(list(zip(strips, marks)), ranges)
    faint_strips = set(ops.get_faint_strips(list(zip(strips, marks)), ranges))
    return [(strip_marks, strip_no in faint_strips) for strip_no, strip_marks in enumerate(marks)]


def test_blank_rows_on_paper_darkening_down_the_page_read_blank(ops):
    strips = [
        [level + 3.0, level, level + 1.0, level - 2.0]
        for level in (228.0 - 2.0 * row for row in range(15))
    ]
    for marks, _ in read_block(ops, strips):
        assert not any(marks)


def test_traced_darkened_blank_rows_read_blank(ops):
    strips = DARKENED_BLANK_ROWS * 3
    for marks, _ in read_block(ops, strips):
        assert not any(marks)


def test_grey_pencil_mark_reads_without_a_flag(ops):
    strips = [BLANK_ROW] * 5 + [GREY_MARK_ROW] + [BLANK_ROW] * 5
    marks, is_faint = read_block(ops, strips)[5]
    assert marks == [False, False, True, False]
    assert not is_faint


def test_three_mark_rows_in_a_multi_correct_section_read(ops):
    multi_row = [110.0, 105.0, 108.0, 230.0]
    strips = [multi_row] * 6 + [BLANK_ROW] * 5
    for marks, _ in read_block(ops, strips)[:6]:
        assert marks == [True, True, True, False]


def test_whitener_bubble_does_not_make_the_rest_read_marked(ops):
    whitener_row = [228.0, 252.0, 226.0, 227.0]
    strips = [BLANK_ROW] * 5 + [whitener_row] + [BLANK_ROW] * 5
    marks, _ = read_block(ops, strips)[5]
    assert not any(marks)


def test_clipped_white_bubble_does_not_flood_a_digit_column(ops):
    digit_column = [217.0, 220.3, 217.4, 218.6, 218.3, 224.3, 221.2, 222.8, 224.2, 226.2, 222.1, 222.3, 255.0]
    strips = [digit_column] * 5
    for marks, _ in read_block(ops, strips):
        assert not any(marks)


def test_white_paper_keeps_dark_marks(ops):
    white_blank = [236.2, 251.2, 251.9, 249.8]
    marked_row = [236.2, 111.9, 251.2, 251.9]
    strips = [white_blank, marked_row] * 5
    for marks, _ in read_block(ops, strips)[1::2]:
        assert marks == [False, True, False, False]


def test_faint_mark_is_flagged(ops):
    faint_row = [229.2, 225.2, 203.0, 225.0]
    strips = [BLANK_ROW] * 5 + [faint_row] + [BLANK_ROW] * 5
    marks, is_faint = read_block(ops, strips)[5]
    assert not any(marks)
    assert is_faint


def test_light_fill_darker_than_the_old_band_is_flagged(ops):
    light_fill_row = [214.9, 183.8, 213.4, 212.4]
    blank_row = [216.0, 220.5, 218.1, 219.6]
    strips = [blank_row] * 5 + [light_fill_row] + [blank_row] * 5
    _, is_faint = read_block(ops, strips)[5]
    assert is_faint


def test_printed_digit_that_darkens_one_option_on_every_row_is_not_flagged(ops):
    printed_digit_rows = [
        [220.6, 204.7, 207.7, 192.4],
        [221.8, 205.4, 203.7, 192.4],
        [217.6, 204.5, 207.4, 189.1],
        [219.0, 206.4, 203.8, 195.8],
    ]
    for _, is_faint in read_block(ops, printed_digit_rows * 3):
        assert not is_faint


def test_erased_answer_beside_a_clear_answer_is_not_flagged(ops):
    erased_and_answered_row = [216.8, 193.1, 214.9, 55.7]
    blank_row = [224.0, 222.1, 223.5, 224.6]
    strips = [blank_row] * 5 + [erased_and_answered_row] + [blank_row] * 5
    marks, is_faint = read_block(ops, strips)[5]
    assert marks == [False, False, False, True]
    assert not is_faint


def test_evenly_grey_row_is_not_flagged(ops):
    grey_row = [207.3, 207.4, 205.9, 206.7]
    blank_row = [228.0, 227.5, 228.4, 227.9]
    strips = [blank_row] * 5 + [grey_row] + [blank_row] * 5
    _, is_faint = read_block(ops, strips)[5]
    assert not is_faint


def test_answer_read_from_a_faint_mark_is_flagged(ops):
    faint_answer_row = [230.9, 200.2, 230.7, 226.6]
    blank_row = [231.0, 230.4, 230.8, 229.9]
    strips = [blank_row] * 5 + [faint_answer_row] + [blank_row] * 5
    marks, is_faint = read_block(ops, strips)[5]
    assert marks == [False, True, False, False]
    assert is_faint


def test_filled_bubble_dropped_by_a_strict_bubble_threshold_is_flagged(ops):
    filled_row = [221.9, 150.8, 220.3, 221.8]
    blank_row = [222.5, 220.1, 221.5, 219.5]
    strips = [blank_row] * 5 + [filled_row] + [blank_row] * 5
    marks, is_faint = read_block(ops, strips, bubble_threshold=0.6)[5]
    assert not any(marks)
    assert is_faint


def test_strips_longer_than_five_bubbles_are_never_flagged(ops):
    column = [230.0] * 5 + [205.0] * 5
    strips = [column] * 3
    assert ops.get_faint_strips([(strip, [False] * len(strip)) for strip in strips], [(0, 3)]) == []


def test_short_strips_have_no_paper_level_and_keep_the_page_threshold(ops):
    strips = [[230.0, 120.0], [225.0], BLANK_ROW]
    paper_levels = ops.get_paper_levels(strips, [(0, 3)])
    assert paper_levels[:2] == [None, None]
    assert ops.read_strip_against_paper(strips[0], None, PAGE_THRESHOLD)[1] == PAGE_THRESHOLD


def test_short_strips_do_not_pull_down_their_neighbours_paper_level(ops):
    strips = [[90.0, 85.0], [88.0], BLANK_ROW]
    paper_levels = ops.get_paper_levels(strips, [(0, 3)])
    assert paper_levels[2] > 220


@pytest.mark.parametrize("marked_rows", [5, 6, 8, 11])
def test_dense_multi_correct_rows_with_varied_shading_read_at_the_block_start(ops, marked_rows):
    multi_row = [110.0, 95.0, 130.0, 230.0]
    strips = [multi_row] * marked_rows + [BLANK_ROW] * (11 - marked_rows)
    for marks, _ in read_block(ops, strips)[:marked_rows]:
        assert marks == [True, True, True, False]


def test_blank_rows_on_a_grey_blurry_sheet_read_blank(ops):
    grey_blank_rows = [
        [193.8, 180.8, 186.0, 184.0],
        [192.6, 182.3, 175.1, 185.7],
        [190.2, 184.4, 181.0, 187.3],
    ]
    for marks, _ in read_block(ops, grey_blank_rows * 4):
        assert not any(marks)


@pytest.mark.parametrize("marked_rows", [6, 11])
def test_fully_marked_dark_rows_at_the_block_start_read_all_marked(ops, marked_rows):
    dark_row = [60.0, 70.0, 80.0, 75.0]
    strips = [dark_row] * marked_rows + [BLANK_ROW] * (11 - marked_rows)
    for marks, _ in read_block(ops, strips)[:marked_rows]:
        assert all(marks)


def test_blank_row_with_a_bright_first_bubble_does_not_read_the_printed_options(ops):
    traced_rows = [
        [216.6, 199.6, 206.7, 194.4],
        [224.2, 191.5, 204.2, 182.6],
        [225.4, 196.6, 203.9, 184.5],
        [219.9, 192.8, 201.8, 180.9],
        [218.2, 201.3, 81.8, 188.4],
        [224.9, 197.0, 203.4, 186.2],
        [227.2, 200.7, 199.1, 75.3],
        [221.3, 193.7, 196.6, 180.2],
        [218.0, 209.8, 206.8, 193.5],
        [218.0, 206.8, 207.9, 197.0],
        [226.5, 212.7, 205.2, 209.3],
    ]
    marks = [strip_marks for strip_marks, _ in read_block(ops, traced_rows)]
    assert marks[1] == [False, False, False, False]
    assert marks[4] == [False, False, True, False]
    assert marks[6] == [False, False, False, True]


def test_pale_answer_among_blank_rows_still_reads(ops):
    pale_answer_row = [222.0, 190.0, 221.0, 220.0]
    blank_row = [224.0, 222.1, 223.5, 224.6]
    strips = [blank_row] * 5 + [pale_answer_row] + [blank_row] * 5
    marks, _ = read_block(ops, strips)[5]
    assert marks == [False, True, False, False]
