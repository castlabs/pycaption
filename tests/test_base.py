import pytest

from pycaption.base import CaptionList, Caption, CaptionNode, CaptionSet


class TestCaption:
    def setup_method(self):
        self.caption = Caption(0, 999999999999, ['test'])

    def test_format_start(self):
        assert self.caption.format_start() == '00:00:00.000'

    def test_format_end(self):
        assert self.caption.format_end() == '13:46:39.999'


class TestCaptionList:
    def setup_method(self):
        self.layout_info = "My Layout"
        self.caps = CaptionList([1, 2, 3], layout_info=self.layout_info)

    def test_splice(self):
        newcaps = self.caps[1:]

        assert isinstance(newcaps, CaptionList)
        assert newcaps.layout_info == self.layout_info

    def test_mul(self):
        newcaps = self.caps * 2

        assert isinstance(newcaps, CaptionList)
        assert newcaps.layout_info == self.layout_info

    def test_rmul(self):
        newcaps = 2 * self.caps

        assert isinstance(newcaps, CaptionList)
        assert newcaps.layout_info == self.layout_info

    def test_add_list_to_caption_list(self):
        newcaps = self.caps + [9, 8, 7]

        assert isinstance(newcaps, CaptionList)
        assert newcaps.layout_info == self.layout_info

    def test_add_two_caption_lists(self):
        newcaps = self.caps + CaptionList([4], layout_info=None)

        assert isinstance(newcaps, CaptionList)
        assert newcaps.layout_info == self.layout_info

        newcaps = self.caps + CaptionList([4], layout_info=self.layout_info)

        assert isinstance(newcaps, CaptionList)
        assert newcaps.layout_info == self.layout_info

        with pytest.raises(ValueError):
            newcaps = self.caps + CaptionList([4], layout_info="Other Layout")


class TestCaptionSetRemoveStyling:
    def setup_method(self):
        nodes = [
            CaptionNode.create_style(True, {"italics": True}),
            CaptionNode.create_text("hello"),
            CaptionNode.create_style(False, {"italics": True}),
            CaptionNode.create_break(),
            CaptionNode.create_text("world"),
        ]
        self.caption = Caption(0, 1000, nodes, style={"italics": True})
        self.caption_set = CaptionSet({"en": CaptionList([self.caption])})

    def test_removes_style_nodes(self):
        self.caption_set.remove_styling()

        node_types = [node.type_ for node in self.caption.nodes]
        assert CaptionNode.STYLE not in node_types

    def test_clears_caption_style_attribute(self):
        self.caption_set.remove_styling()

        assert self.caption.style == {}

    def test_preserves_text_and_break_nodes(self):
        self.caption_set.remove_styling()

        remaining = [
            (node.type_, node.content) for node in self.caption.nodes
        ]
        assert remaining == [
            (CaptionNode.TEXT, "hello"),
            (CaptionNode.BREAK, None),
            (CaptionNode.TEXT, "world"),
        ]


class TestCaptionSetEnforceMinGap:
    @staticmethod
    def _caption_set(*timings_ms):
        captions = [
            Caption(start * 1000, end * 1000, [CaptionNode.create_text(f"text {i}")])
            for i, (start, end) in enumerate(timings_ms)
        ]
        return CaptionSet({"en": CaptionList(captions)})

    @staticmethod
    def _timings_ms(caption_set):
        return [(c.start // 1000, c.end // 1000) for c in caption_set.get_captions("en")]

    def test_overlapping_touching_and_close_captions_are_moved(self):
        caption_set = self._caption_set((0, 1000), (900, 2000), (2000, 3000), (3001, 4000))

        result = caption_set.enforce_min_gap(min_sub_gap_ms=84)

        assert result["moved"] == 3
        assert self._timings_ms(caption_set) == [(0, 1000), (1084, 2000), (2084, 3000), (3084, 4000)]

    def test_gap_of_exactly_min_sub_gap_is_kept(self):
        caption_set = self._caption_set((0, 1000), (1083, 2000), (2084, 3000))

        result = caption_set.enforce_min_gap(min_sub_gap_ms=84)

        assert result["moved"] == 1
        assert self._timings_ms(caption_set) == [(0, 1000), (1084, 2000), (2084, 3000)]

    def test_long_overlap_is_left_alone(self):
        # a sign shown over two lines of dialogue
        caption_set = self._caption_set((1000, 9000), (2000, 4000), (4001, 6000), (9001, 11000))

        caption_set.enforce_min_gap(min_sub_gap_ms=84)

        assert self._timings_ms(caption_set) == [(1000, 9000), (2000, 4000), (4084, 6000), (9084, 11000)]

    def test_previous_caption_is_trimmed_when_caption_is_too_short_to_move(self):
        caption_set = self._caption_set((0, 1000), (1001, 1050))

        result = caption_set.enforce_min_gap(min_sub_gap_ms=84)

        assert result["trimmed"] == 1
        assert self._timings_ms(caption_set) == [(0, 917), (1001, 1050)]

    def test_short_captions_split_the_missing_gap(self):
        caption_set = self._caption_set((0, 100), (101, 200))

        result = caption_set.enforce_min_gap(min_sub_gap_ms=84)

        assert result["split"] == 1
        assert self._timings_ms(caption_set) == [(0, 58), (142, 200)]

    def test_unresolvable_gap_is_reported_and_left_unchanged(self):
        caption_set = self._caption_set((0, 30), (31, 60))

        result = caption_set.enforce_min_gap(min_sub_gap_ms=84)

        assert result["unresolved"] == [caption_set.get_captions("en")[1]]
        assert self._timings_ms(caption_set) == [(0, 30), (31, 60)]

    def test_captions_with_same_start_are_moved_together(self):
        caption_set = self._caption_set((0, 1000), (1001, 2000), (1001, 3000))

        result = caption_set.enforce_min_gap(min_sub_gap_ms=84)

        assert result["moved"] == 1
        assert self._timings_ms(caption_set) == [(0, 1000), (1084, 2000), (1084, 3000)]

    def test_sane_start_times_only_fixes_overlapping_and_touching_captions(self):
        # make_sure_of_sane_start_times_and_gap is what SCC input relies on: its output must not change
        caption_set = self._caption_set((0, 1000), (900, 2000), (2000, 3000), (3001, 4000), (5000, 9000), (6000, 7000))

        caption_set.make_sure_of_sane_start_times_and_gap()

        assert self._timings_ms(caption_set) == [
            (0, 1000), (1250, 2000), (2250, 3000), (3001, 4000), (5000, 9000), (7000, 7000)
        ]
