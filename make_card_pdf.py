"""Generate a printable PDF of faction cards with AI images  - one page per faction."""

import os
from fpdf import FPDF

IMG_DIR = os.path.join(os.path.dirname(__file__), "ai_card_image", "Card Images")
OUT_PDF = os.path.join(os.path.dirname(__file__), "anarchy_cards_poster.pdf")

# Card data: only cards that have images
FACTIONS = [
    {
        "name": "The Press (Propagandist)",
        "color": (90, 170, 90),
        "bg": (20, 35, 20),
        "cards": [
            {"name": "Print Run", "img": "Print Run.png",
             "event": "Le Pere Peinard newspaper", "date": "1889-1894",
             "effect": "Convert 2 loyal->street in city with your press.",
             "flavor": "Emile Pouget's fiery anarchist paper in Parisian slang reached thousands of workers and eroded faith in the Republic.",
             "rarity": "common", "type": "action"},
            {"name": "Martyrdom Story", "img": "Martyrdom Story.png",
             "event": "Execution of Ravachol", "date": "1892",
             "effect": "REACTION: When any anarchist arrested, convert 3 street->green.",
             "flavor": "Ravachol went to the guillotine singing 'Vive l'anarchie!'  - his defiant death created more anarchists than his bombs.",
             "rarity": "uncommon", "type": "reaction"},
            {"name": "National Broadsheet", "img": "National Broadsheet.png",
             "event": "Jean Grave's La Société Mourante", "date": "1893",
             "effect": "Convert 1 loyal->street in EVERY city with press. Need 3+ press cities.",
             "flavor": "Grave's book was seized by police but already everywhere  - a manifesto that reached every corner of France.",
             "rarity": "legendary", "type": "action"},
        ],
    },
    {
        "name": "The Organizers",
        "color": (170, 90, 170),
        "bg": (30, 20, 35),
        "cards": [
            {"name": "Build Safe House", "img": "Build Safe House.png",
             "event": "Bourses du Travail", "date": "1887-1900s",
             "effect": "Place safe house in city with 2+ of your workers.",
             "flavor": "Worker-run labor exchanges served as meeting halls, libraries, and secret organizing spaces across France.",
             "rarity": "common", "type": "action"},
            {"name": "General Strike", "img": "General Strike.png",
             "event": "The 1906 General Strike", "date": "1906",
             "effect": "Industrial cities with safe houses: govt loses card draws next round.",
             "flavor": "200,000 workers walked out demanding the 8-hour day. Factories stopped, ports went silent. The government deployed 50,000 troops.",
             "rarity": "rare", "type": "action"},
            {"name": "Revolution", "img": "Revolution.png",
             "event": "The Paris Commune", "date": "1871",
             "effect": "ALL safe house cities with 2+ organizer workers rise simultaneously!",
             "flavor": "March 18, 1871: Paris rose. Workers seized the cannons, soldiers refused to fire, the government fled. For 72 days, Paris governed itself.",
             "rarity": "legendary", "type": "action"},
        ],
    },
    {
        "name": "The Militants",
        "color": (196, 72, 62),
        "bg": (35, 20, 20),
        "cards": [
            {"name": "Assassination", "img": "Assassination.png",
             "event": "Assassination of President Carnot", "date": "1894",
             "effect": "Kill 3 loyalists. 2 street->green. +2 suspicion. 1 destruction pt.",
             "flavor": "Sante Caserio stabbed President Carnot in Lyon  - revenge for his refusal to pardon Vaillant and Emile Henry.",
             "rarity": "uncommon", "type": "action"},
            {"name": "Bombing", "img": "Vaillant bombs the Chamber of Deputies.png",
             "event": "Vaillant bombs the Chamber of Deputies", "date": "1893",
             "effect": "Destroy ANY building. Kill 2. +3 suspicion. 2 destruction pts.",
             "flavor": "Vaillant hurled a nail bomb into the Chamber of Deputies. The attack on parliament itself terrified the ruling class.",
             "rarity": "rare", "type": "action"},
            {"name": "Propaganda of the Deed", "img": "\u00c9mile Henry bombs Caf\u00e9 Terminus.png",
             "event": "Emile Henry bombs Cafe Terminus", "date": "1894",
             "effect": "Kill 4 people. Each radicalizes 1 street->green. +5 suspicion. 3 destruction pts.",
             "flavor": "Henry threw a bomb into Cafe Terminus targeting the bourgeoisie directly. He declared 'there are no innocent bourgeois.'",
             "rarity": "rare", "type": "action"},
        ],
    },
    {
        "name": "The Government",
        "color": (74, 122, 191),
        "bg": (20, 25, 35),
        "cards": [
            {"name": "Raid", "img": "Raid.png",
             "event": "Raids on anarchist printing presses", "date": "1892-1894",
             "effect": "Destroy 1 building OR arrest 3 workers. Need patrol/infiltrate.",
             "flavor": "Police conducted predawn raids on anarchist print shops  - smashing presses, seizing subscriber lists, arresting everyone.",
             "rarity": "uncommon", "type": "action"},
            {"name": "Show Trial", "img": "Show Trial.png",
             "event": "Trial and execution of Ravachol", "date": "1892",
             "effect": "Execute 1 prisoner. 2 green->street. If 4+ green, 2 radicalize instead.",
             "flavor": "Ravachol's trial was meant to terrify  - but his courage at the scaffold made him a martyr. 'La Ravachole' became an anthem.",
             "rarity": "rare", "type": "action"},
            {"name": "Crackdown", "img": "Crackdown.png",
             "event": "La Semaine Sanglante (Bloody Week)", "date": "1871",
             "effect": "Destroy ALL buildings + arrest ALL in a city. But 3 loyal defect.",
             "flavor": "Versaillais troops slaughtered an estimated 20,000 Communards. The most violent repression in French history.",
             "rarity": "legendary", "type": "action"},
        ],
    },
]

RARITY_STARS = {"common": "", "uncommon": "*", "rare": "**", "legendary": "***"}


class CardPDF(FPDF):
    def __init__(self):
        super().__init__("L", "mm", "A4")  # Landscape for wider layout
        self.set_auto_page_break(auto=False)

    def draw_card(self, x, y, card, faction_color, card_w=85, card_h=120):
        """Draw one card at (x, y) with image, title, effect, flavor."""
        r, g, b = faction_color
        img_path = os.path.join(IMG_DIR, card["img"])

        # Card background
        self.set_fill_color(22, 22, 30)
        self.rect(x, y, card_w, card_h, "F")

        # Faction color border
        self.set_draw_color(r, g, b)
        self.set_line_width(0.8)
        self.rect(x, y, card_w, card_h, "D")

        # Inner padding
        ix = x + 3
        iw = card_w - 6

        # -- Event title (top) --
        self.set_font("Helvetica", "B", 6)
        self.set_text_color(r, g, b)
        self.set_xy(ix, y + 2)
        self.cell(iw, 3.5, card["event"], align="C")

        # Date
        self.set_font("Helvetica", "", 5)
        self.set_text_color(120, 120, 120)
        self.set_xy(ix, y + 5.5)
        self.cell(iw, 3, card["date"], align="C")

        # -- Image --
        img_y = y + 9.5
        img_h = 55
        if os.path.exists(img_path):
            # Dark background behind image
            self.set_fill_color(15, 15, 22)
            self.rect(ix, img_y, iw, img_h, "F")
            try:
                self.image(img_path, ix + 0.5, img_y + 0.5, iw - 1, img_h - 1)
            except Exception:
                self.set_font("Helvetica", "", 20)
                self.set_text_color(60, 60, 60)
                self.set_xy(ix, img_y + 15)
                self.cell(iw, 20, "?", align="C")
        else:
            self.set_fill_color(15, 15, 22)
            self.rect(ix, img_y, iw, img_h, "F")

        # -- Card name + rarity --
        name_y = img_y + img_h + 1.5
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(230, 224, 210)
        self.set_xy(ix, name_y)
        self.cell(iw - 15, 4, card["name"])

        stars = RARITY_STARS.get(card["rarity"], "")
        if stars:
            rarity_colors = {
                "uncommon": (74, 122, 191),
                "rare": (170, 90, 170),
                "legendary": (200, 184, 115),
            }
            rc = rarity_colors.get(card["rarity"], (150, 150, 150))
            self.set_text_color(*rc)
            self.set_font("Helvetica", "B", 7)
            self.set_xy(ix + iw - 15, name_y)
            self.cell(15, 4, stars, align="R")

        # Divider line
        div_y = name_y + 4.5
        self.set_draw_color(60, 60, 60)
        self.set_line_width(0.2)
        self.line(ix, div_y, ix + iw, div_y)

        # -- Effect text --
        self.set_font("Helvetica", "", 5.5)
        self.set_text_color(176, 168, 144)
        self.set_xy(ix, div_y + 1)
        self.multi_cell(iw, 3, card["effect"])

        # -- Flavor text (italic, at bottom) --
        flavor_y = card_h + y - 18
        self.set_font("Helvetica", "I", 4.5)
        self.set_text_color(128, 120, 104)
        self.set_xy(ix, flavor_y)
        flavor = card["flavor"]
        if len(flavor) > 160:
            flavor = flavor[:157] + "..."
        self.multi_cell(iw, 2.5, f'"{flavor}"')

        # -- Type + faction badge --
        badge_y = card_h + y - 5
        self.set_font("Helvetica", "B", 4.5)
        type_text = card["type"].upper()
        if card["type"] == "reaction":
            self.set_text_color(200, 168, 74)
        else:
            self.set_text_color(150, 150, 150)
        self.set_xy(ix, badge_y)
        self.cell(iw / 2, 3, type_text)

        self.set_text_color(r, g, b)
        self.set_xy(ix + iw / 2, badge_y)
        self.set_font("Helvetica", "", 4.5)
        self.cell(iw / 2, 3, card["rarity"].upper(), align="R")


def build_pdf():
    pdf = CardPDF()

    for faction in FACTIONS:
        pdf.add_page()
        r, g, b = faction["color"]
        br, bg, bb = faction["bg"]

        # Page background
        pdf.set_fill_color(10, 10, 15)
        pdf.rect(0, 0, 297, 210, "F")

        # Faction header
        pdf.set_font("Helvetica", "B", 22)
        pdf.set_text_color(r, g, b)
        pdf.set_xy(0, 8)
        pdf.cell(297, 10, faction["name"], align="C")

        # Decorative line
        pdf.set_draw_color(r, g, b)
        pdf.set_line_width(0.4)
        line_w = 80
        mid = 297 / 2
        pdf.line(mid - line_w, 20, mid + line_w, 20)

        # Subtitle
        pdf.set_font("Helvetica", "", 7)
        pdf.set_text_color(100, 100, 100)
        pdf.set_xy(0, 21)
        pdf.cell(297, 5, "La Propagande par le Fait  - France 1871-1906", align="C")

        # Cards layout  - center them
        cards = faction["cards"]
        card_w = 85
        card_h = 120
        gap = 8
        total_w = len(cards) * card_w + (len(cards) - 1) * gap
        start_x = (297 - total_w) / 2
        card_y = 35

        for i, card in enumerate(cards):
            cx = start_x + i * (card_w + gap)
            pdf.draw_card(cx, card_y, card, faction["color"], card_w, card_h)

        # Bottom caption
        pdf.set_font("Helvetica", "I", 6)
        pdf.set_text_color(80, 80, 80)
        pdf.set_xy(0, 165)
        pdf.cell(297, 4, f"{len(cards)} cards  - each tied to a real historical event from the French anarchist movement", align="C")

    pdf.output(OUT_PDF)
    print(f"PDF saved: {OUT_PDF}")
    print(f"Pages: {len(FACTIONS)}")


if __name__ == "__main__":
    build_pdf()
