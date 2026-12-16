LESSON = [
    (
        "What does half mean?",
        "circle",
        1,
        2,
        "Imagine sharing a round cake with a friend. You both want exactly the same amount. Where should you cut it? A straight cut through the centre gives two equal pieces. Take one piece and leave the other for your friend. The coloured part shows your share. You have one half of the cake.",
    ),
    (
        "Equal parts matter",
        "strip",
        1,
        4,
        "Now picture a chocolate bar. We want to share it fairly among four children. Each child must get the same amount of chocolate. Divide the bar into four equal pieces. Count the spaces, not the lines between them. One coloured piece is one quarter. Four quarters put together would make the whole bar again.",
    ),
    (
        "Reading a fraction",
        "circle",
        3,
        4,
        "Look at the circle. How many equal pieces can you count in the whole circle? There are four. That number goes below the fraction line. We call it the denominator. Now count the coloured pieces. There are three. That number goes above the line. We call it the numerator. Read this fraction as three quarters.",
    ),
    (
        "One half, two ways",
        "compare",
        1,
        2,
        "Here are two bars of exactly the same length. The first is divided into halves. The second is divided into quarters. Watch where the colour stops on each bar. The ends line up. Cutting each half into two smaller parts changes the number of pieces, but it does not change the amount. One half equals two quarters.",
    ),
    (
        "A point on a line",
        "line",
        3,
        4,
        "Fractions are numbers too. On this number line, the distance from zero to one represents a whole. Divide that distance into four equal steps. Start at zero and move to the right. One step takes you to one quarter. Two steps take you halfway. After three steps you land at three quarters, just one step away from one.",
    ),
    (
        "A real example",
        "strip",
        2,
        3,
        "Suppose you have a ribbon divided into three equal lengths. You need two lengths to decorate a card. What fraction of the ribbon will you use? Start by counting all three equal sections. Then count the two sections you need. You will use two thirds of the ribbon. The uncoloured section shows the one third left over.",
    ),
    (
        "Can you name it?",
        "quiz",
        5,
        8,
        "Look at the coloured slices in this circle. Can you work out the fraction before the answer appears? First count every slice, including the pale ones. Then count just the coloured slices. Think about which number belongs below the line. There are eight equal slices and five are coloured. The answer is five eighths. Three eighths remain uncoloured.",
    ),
    (
        "Try it on paper",
        "compare",
        2,
        3,
        "Take a sheet of paper and draw two bars of the same length. Divide the first into thirds and shade two parts. Divide the second into six equal parts. How many should you shade to match the first bar? Four sixths cover the same length as two thirds. Remember to check for equal parts, count the total, and then count the shaded parts.",
    ),
]


def demo():
    return [
        dict(on_screen_text=h, visual_type=k, numerator=a, denominator=b, narration=t)
        for h, k, a, b, t in LESSON
    ]
