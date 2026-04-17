"""Generate poster PDF: faction overviews + card event summaries. White background, colored faction borders.
Compact layout: 2 factions per A4 page (half-page each)."""

import os
from fpdf import FPDF

IMG_DIR = os.path.join(os.path.dirname(__file__), "ai_card_image", "Card Images")
OUT_PDF = os.path.join(os.path.dirname(__file__), "anarchy_poster.pdf")

FACTIONS = [
    {
        "name": "THE PRESS",
        "subtitle": "Propagandist",
        "color": (60, 140, 60),
        "background": (
            "The anarchist press was the movement's beating heart. From 1880-1900, over 100 anarchist "
            "newspapers circulated in France, cheap, inflammatory, and unstoppable."
        ),
        "figures": "Pouget (Le Pere Peinard), Grave (La Revolte), Faure (Le Libertaire), Louise Michel",
        "operation": "Print, distribute, convert. Turn every arrest into a headline, every execution into a martyr.",
        "cards": [
            {
                "name": "Print Run",
                "img": "Print Run.png",
                "event": "Le Pere Peinard, Paris, 1889-1894",
                "summary": (
                    "Emile Pouget launched Le Pere Peinard in 1889, writing in raw Parisian street slang "
                    "so factory workers and labourers could understand anarchist ideas. The paper mocked "
                    "politicians, ridiculed the rich through dirty jokes, and explained direct action in "
                    "plain language. It reached over 10,000 readers weekly. Police repeatedly seized copies "
                    "but readers hid them in boots and lunchboxes. Effect: created a mass anarchist "
                    "readership among the working class and normalised anti-state ideas across Paris."
                ),
            },
            {
                "name": "Martyrdom Story",
                "img": "Martyrdom Story.png",
                "event": "Execution of Ravachol, Paris, July 1892",
                "summary": (
                    "Francois-Claudius Ravachol bombed the homes of two judges who had sentenced anarchists. "
                    "Arrested after being recognised by a waiter, he was tried and condemned to death. He walked "
                    "to the guillotine singing and shouted 'Vive l'anarchie!' as the blade fell. Within weeks, "
                    "'La Ravachole', a song glorifying him, was sung in every working-class bar in France. "
                    "Effect: his defiant death radicalised thousands. The press turned a criminal into a folk "
                    "hero and recruitment surged across anarchist groups."
                ),
            },
            {
                "name": "National Broadsheet",
                "img": "National Broadsheet.png",
                "event": "Jean Grave's 'La Societe Mourante', Paris, 1893",
                "summary": (
                    "Jean Grave, editor of La Revolte, published 'La Societe Mourante et l'Anarchie' (Dying "
                    "Society and Anarchy), a theoretical manifesto arguing capitalism was collapsing from within. "
                    "He printed it cheaply and shipped copies across France through anarchist networks. Police "
                    "seized 1,200 copies but thousands were already in circulation in every major city. "
                    "Effect: it became the intellectual foundation of French anarchism, converting educated "
                    "sympathisers and giving the movement theoretical legitimacy beyond street violence."
                ),
            },
        ],
    },
    {
        "name": "THE ORGANIZERS",
        "subtitle": "Organizer",
        "color": (140, 60, 140),
        "background": (
            "After the Commune's fall in 1871, survivors built infrastructure for the next revolution. "
            "The Bourses du Travail became the network: union hall, secret society, mutual aid center."
        ),
        "figures": "Pelloutier (Bourses architect), Kropotkin (Mutual Aid), Pouget (CGT), Communard exiles",
        "operation": "Connect, organize, wait. Build a web of safe houses so vast that when the signal comes, every city rises.",
        "cards": [
            {
                "name": "Build Safe House",
                "img": "Build Safe House.png",
                "event": "Bourses du Travail, across France, 1887-1900s",
                "summary": (
                    "Fernand Pelloutier built the Bourses du Travail (labour exchanges) into a nationwide "
                    "anarchist infrastructure. Publicly they offered job listings, literacy classes, and "
                    "libraries. Behind closed doors they housed organising cells, hidden printing presses, "
                    "and escape route networks for fugitives. By 1902 there were 74 Bourses coordinating "
                    "over 200,000 workers. Effect: created a parallel society within the Republic. When the "
                    "state crushed one node, the network survived. They became the skeleton of the CGT, "
                    "France's most powerful trade union."
                ),
            },
            {
                "name": "General Strike",
                "img": "General Strike.png",
                "event": "The 1906 May Day Strike, nationwide",
                "summary": (
                    "On May 1st 1906, the CGT called a general strike demanding the eight-hour workday. "
                    "200,000 workers walked off the job simultaneously. Coal mines shut down, ports went "
                    "silent, factories stopped. The government deployed 50,000 troops to Paris alone and "
                    "arrested CGT leaders including Griffuelhes and Pouget. The workers never fired a shot. "
                    "Effect: although the strike was suppressed, it terrified the ruling class and proved "
                    "that organised labour could paralyse the entire economy. The eight-hour day was "
                    "eventually won in 1919."
                ),
            },
            {
                "name": "Revolution",
                "img": "Revolution.png",
                "event": "The Paris Commune, March-May 1871",
                "summary": (
                    "After France's defeat in the Franco-Prussian War, the government tried to disarm Paris. "
                    "On March 18, troops were sent to seize the cannons of Montmartre. Soldiers refused to "
                    "fire on civilians. Two generals were shot by their own men. By nightfall the government "
                    "fled to Versailles and Paris belonged to its people. For 72 days the Commune governed: "
                    "free secular schools, equal pay for women, direct democracy, separation of church and "
                    "state. Effect: although crushed in Bloody Week, the Commune became the founding myth of "
                    "revolutionary socialism worldwide. Marx, Lenin, and every anarchist movement since has "
                    "drawn inspiration from it."
                ),
            },
        ],
    },
    {
        "name": "THE MILITANTS",
        "subtitle": "Militant",
        "color": (180, 55, 45),
        "background": (
            "'Propaganda of the Deed': one dramatic act of violence could awaken the masses. "
            "Between 1892-1894, bombers terrorized France targeting judges, politicians, and parliament."
        ),
        "figures": "Ravachol (bomber), Vaillant (parliament), Emile Henry (cafe), Caserio (assassinated President)",
        "operation": "Strike, terrify, radicalize. Every attack proves the state is vulnerable. Violence is the message.",
        "cards": [
            {
                "name": "Assassination",
                "img": "Assassination.png",
                "event": "Murder of President Carnot, Lyon, June 24 1894",
                "summary": (
                    "Italian anarchist Sante Caserio, aged 20, waited at a public procession in Lyon and "
                    "stabbed President Sadi Carnot in the chest with a kitchen knife. Carnot had refused "
                    "to pardon the condemned bombers Vaillant and Emile Henry. Carnot bled to death within "
                    "hours. Caserio was arrested on the spot and guillotined in August. Effect: the "
                    "assassination of a head of state shocked all of Europe. It triggered the Lois "
                    "Scelerates (villainous laws) giving police sweeping powers to arrest anarchists. It "
                    "also inspired a wave of anarchist assassinations across Europe: King Umberto of Italy "
                    "(1900), Empress Elisabeth of Austria (1898), and US President McKinley (1901)."
                ),
            },
            {
                "name": "Bombing",
                "img": "Vaillant bombs the Chamber of Deputies.png",
                "event": "Vaillant bombs the Chamber of Deputies, Paris, Dec 9 1893",
                "summary": (
                    "Auguste Vaillant was homeless, starving, and desperate. He built a nail bomb from a "
                    "saucepan packed with nails and threw it from the public gallery into the Chamber of "
                    "Deputies while parliament was in session. The explosion wounded 20 deputies but killed "
                    "no one. Nails embedded in the walls around legislators' heads. Vaillant was arrested, "
                    "tried, and guillotined despite having killed nobody. Effect: it was the first direct "
                    "attack on the French parliament itself. The government passed emergency anti-anarchist "
                    "laws within days. Vaillant's execution for a non-lethal act outraged even moderate "
                    "republicans and directly motivated Emile Henry's next attack."
                ),
            },
            {
                "name": "Propaganda of the Deed",
                "img": "\u00c9mile Henry bombs Caf\u00e9 Terminus.png",
                "event": "Emile Henry bombs Cafe Terminus, Paris, Feb 12 1894",
                "summary": (
                    "Emile Henry, 21, son of a Communard exile, walked into the bourgeois Cafe Terminus "
                    "at Gare Saint-Lazare during the evening rush and threw a nail bomb. One person was "
                    "killed and 20 wounded, all ordinary civilians drinking coffee. At his trial Henry "
                    "delivered a famous speech: 'There are no innocent bourgeois.' He argued that anyone "
                    "who benefited from the system was complicit. He was guillotined in May 1894. Effect: "
                    "this was the most controversial anarchist attack because it deliberately targeted "
                    "civilians. It split the movement: some praised Henry's logic, others condemned the "
                    "killing of innocents. It gave the government justification for the mass Trial of the "
                    "Thirty, which tried to destroy the entire anarchist movement."
                ),
            },
        ],
    },
    {
        "name": "THE GOVERNMENT",
        "subtitle": "The Third Republic",
        "color": (50, 100, 170),
        "background": (
            "Born from defeat (1870) and baptized in blood (crushing the Commune, 1871). "
            "Terrified of revolution, the state built a surveillance apparatus of informants and repressive laws."
        ),
        "figures": "Lepine (Prefect of Police), judges of the Proces des Trente, Versaillais generals (MacMahon, Galliffet)",
        "operation": "Watch, infiltrate, crush. Patrol the cafes, plant informants, wait for a bomb, then justify sweeping arrests.",
        "cards": [
            {
                "name": "Raid",
                "img": "Raid.png",
                "event": "Raids on anarchist presses, Paris, 1892-1894",
                "summary": (
                    "After each bombing, Prefect of Police Louis Lepine ordered predawn raids on anarchist "
                    "hideouts. Police smashed through doors, seizing printing presses, subscriber lists, "
                    "manuscripts, and correspondence. Every subscriber list led to more arrests in a chain "
                    "reaction. Over 2,000 anarchists were arrested during the 1892-1894 crackdown. Homes "
                    "were searched without warrants under emergency laws. Effect: the raids destroyed the "
                    "visible anarchist press network but drove the movement underground. New presses always "
                    "appeared within weeks. The heavy-handed tactics radicalised moderates and created "
                    "sympathy for anarchists among liberal republicans."
                ),
            },
            {
                "name": "Show Trial",
                "img": "Show Trial.png",
                "event": "Trial of Ravachol and the Trial of the Thirty, 1892-1894",
                "summary": (
                    "The government staged public trials to terrify anarchists into submission. Ravachol's "
                    "1892 trial backfired: he turned the courtroom into a stage, declaring anarchist "
                    "principles and denouncing the rich. During his trial, an accomplice bombed the Very "
                    "restaurant where Ravachol had been recognised. In 1894, the Trial of the Thirty "
                    "attempted to convict the entire anarchist intellectual leadership, including Jean "
                    "Grave and Sebastien Faure. Effect: the Trial of the Thirty collapsed when juries "
                    "acquitted most defendants. The trials gave anarchists a public platform and made the "
                    "government look both brutal and incompetent."
                ),
            },
            {
                "name": "Crackdown",
                "img": "Crackdown.png",
                "event": "La Semaine Sanglante (Bloody Week), Paris, May 21-28 1871",
                "summary": (
                    "After the Commune held Paris for 72 days, Versaillais troops under Marshal MacMahon "
                    "breached the city walls. Over seven days they systematically slaughtered Communards "
                    "neighbourhood by neighbourhood. Summary executions at the Mur des Federes in Pere "
                    "Lachaise cemetery. Between 10,000 and 20,000 Parisians were killed, more than died "
                    "in the entire Reign of Terror. 40,000 were arrested, thousands deported to New "
                    "Caledonia. Effect: Bloody Week traumatised an entire generation. It created the "
                    "martyrs, the exiles, and the burning desire for revenge that fuelled the anarchist "
                    "movement for the next thirty years."
                ),
            },
        ],
    },
]


class PosterPDF(FPDF):
    def __init__(self):
        super().__init__("P", "mm", "A4")  # Portrait, A4
        self.set_auto_page_break(auto=False)
        self.page_w = 210
        self.page_h = 297
        self.margin = 10

    def draw_faction_page(self, faction):
        """Draw one faction per page with large readable fonts."""
        self.add_page()
        r, g, b = faction["color"]
        m = self.margin
        content_w = self.page_w - 2 * m
        y = m

        # ── TITLE ──
        self.set_draw_color(r, g, b)
        self.set_line_width(1.2)
        self.rect(m, y, content_w, 20, "D")
        self.set_font("Helvetica", "B", 22)
        self.set_text_color(r, g, b)
        self.set_xy(m, y + 2)
        self.cell(content_w * 0.6, 16, faction["name"])
        self.set_font("Helvetica", "I", 12)
        self.set_text_color(120, 120, 120)
        self.set_xy(m + content_w * 0.6, y + 4)
        self.cell(content_w * 0.4, 12, faction["subtitle"], align="R")
        y += 24

        # ── OVERVIEW BOX ──
        box_start_y = y
        inner_x = m + 5
        inner_w = content_w - 10
        cy = y + 4

        # Background
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(r, g, b)
        self.set_xy(inner_x, cy)
        self.cell(inner_w, 5, "BACKGROUND")
        cy += 6
        self.set_font("Helvetica", "", 10)
        self.set_text_color(40, 40, 40)
        self.set_xy(inner_x, cy)
        self.multi_cell(inner_w, 5, faction["background"])
        cy = self.get_y() + 2

        # Key figures
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(r, g, b)
        self.set_xy(inner_x, cy)
        self.cell(inner_w, 5, "KEY FIGURES")
        cy += 6
        self.set_font("Helvetica", "", 10)
        self.set_text_color(60, 60, 60)
        self.set_xy(inner_x, cy)
        self.multi_cell(inner_w, 5, faction["figures"])
        cy = self.get_y() + 2

        # Mode of operation
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(r, g, b)
        self.set_xy(inner_x, cy)
        self.cell(inner_w, 5, "MODE OF OPERATION")
        cy += 6
        self.set_font("Helvetica", "I", 10)
        self.set_text_color(40, 40, 40)
        self.set_xy(inner_x, cy)
        self.multi_cell(inner_w, 5, faction["operation"])
        cy = self.get_y() + 4

        box_h = cy - box_start_y
        self.set_draw_color(r, g, b)
        self.set_line_width(0.6)
        self.rect(m, box_start_y, content_w, box_h, "D")
        y = cy + 4

        # ── CARD BOXES stacked vertically ──
        for card in faction["cards"]:
            card_h = self.draw_card(m, y, content_w, card, faction["color"])
            y += card_h + 3

    def draw_card(self, x, y, w, card, color):
        """Draw a card box: name, event, summary. Box fits text."""
        r, g, b = color

        pad = 5
        ix = x + pad
        iw = w - 2 * pad
        ty = y + 4

        # Card name
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(r, g, b)
        self.set_xy(ix, ty)
        self.cell(iw, 7, card["name"])
        ty += 8

        # Event
        self.set_font("Helvetica", "B", 10)
        self.set_text_color(100, 100, 100)
        self.set_xy(ix, ty)
        self.cell(iw, 5, card["event"])
        ty += 7

        # Divider
        self.set_draw_color(200, 200, 200)
        self.set_line_width(0.3)
        self.line(ix, ty, ix + iw, ty)
        ty += 3

        # Summary
        self.set_font("Helvetica", "", 10)
        self.set_text_color(40, 40, 40)
        self.set_xy(ix, ty)
        self.multi_cell(iw, 5, card["summary"])

        # Box ends where text ends
        card_h = self.get_y() - y + 4
        self.set_draw_color(r, g, b)
        self.set_line_width(0.5)
        self.rect(x, y, w, card_h, "D")
        return card_h


def build():
    pdf = PosterPDF()
    for faction in FACTIONS:
        pdf.draw_faction_page(faction)
    pdf.output(OUT_PDF)
    print(f"PDF saved: {OUT_PDF}")
    print(f"Pages: {len(FACTIONS)}")


if __name__ == "__main__":
    build()
