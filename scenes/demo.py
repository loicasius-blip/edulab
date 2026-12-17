from manim import *

class DemoEdulab(Scene):
    def construct(self):
        titre = Text("Bienvenue sur Edulab", font_size=48, color=BLUE)
        formule = MathTex(r"a^2 + b^2 = c^2", font_size=60)
        
        self.play(Write(titre))
        self.wait(1)
        self.play(Transform(titre, formule))
        self.wait(2)
