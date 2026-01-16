import arcade

SCREEN_TITLE = "Origami Cat"
PART = 25


class MyGame(arcade.Window):
    def __init__(self, width, height, title, part):
        super().__init__(width, height, title)
        self.part = part
        arcade.set_background_color(arcade.color.BEIGE)

    def on_draw(self):
        self.clear()

        p = self.part
        c = arcade.color.COOL_BLACK
        w = 4

        seg = [
            ((1, 18), (2, 12)),
            ((1, 18), (4, 15)),
            ((2, 12), (4, 15)),

            ((9, 18), (8, 12)),
            ((9, 18), (6, 15)),
            ((8, 12), (6, 15)),

            ((4, 15), (6, 15)),
            ((5, 15), (5, 9)),

            ((2, 12), (3, 11)),
            ((8, 12), (7, 11)),
            ((3, 11), (5, 9)),
            ((7, 11), (5, 9)),

            ((3, 11), (5, 3)),
            ((7, 11), (5, 3)),
            ((5, 9), (5, 3)),

            ((7, 11), (11, 7)),
            ((11, 7), (11, 4)),
            ((11, 4), (9, 3)),
            ((9, 3), (5, 3)),
        ]

        for (x1, y1), (x2, y2) in seg:
            a = (x1 * p, y1 * p)
            b = (x2 * p, y2 * p)
            arcade.draw_polygon_outline([a, b], c, w)

        tail = [
            (9 * p, 3 * p),
            (11 * p, 4 * p),
            (10 * p, 0 * p),
        ]
        arcade.draw_polygon_outline(tail, c, w)


def setup_game(width=300, height=475, title="Origami Cat", part=25):
    game = MyGame(width, height, title, part)
    return game


def main():
    setup_game(PART * 12, PART * 19, SCREEN_TITLE, PART)
    arcade.run()


if __name__ == "__main__":
    main()
