from django import forms
from django.core.validators import EmailValidator
from django_recaptcha.fields import ReCaptchaField

from catalog.models import Category, Product, ProductVariant
from inventory.models import Inventory

class ContactForm(forms.Form):
    captcha = ReCaptchaField()

    name = forms.CharField(
        max_length=50,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Vaše jméno"}
        ),
    )
    email = forms.EmailField(
        max_length=50,
        validators=[EmailValidator()],
        widget=forms.EmailInput(
            attrs={"class": "form-control", "placeholder": "Email"}
        ),
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={"class": "form-control", "placeholder": "Text"}),
        required=True,
    )


class FilterForm(forms.Form):
    sorting_choices = [
        ("price", "Cena vzestupně"),
        ("-price", "Cena sestupně"),
        ("name", "Název A-Z"),
        ("-name", "Název Z-A"),
    ]

    zpusob_vyroby_choices = [
        ("Skladem", "Skladem"),
        ("Na Míru", "Na Míru"),
    ]

    cut_choices_manual = [
        ("Brazilky", "Brazilky"),
        ("Brazilky na gumičkách", "Brazilky na gumičkách"),
        ("V-string", "V-string"),
        ("Vysoká tanga", "Vysoká tanga"),
        ("Podvazkový pas s gumičkami", "Podvazkový pas s gumičkami"),
        ("Bezkosticová podprsenka", "Bezkosticová podprsenka"),
        ("Podprsenka s kosticemi", "Podprsenka s kosticemi"),
    ]

    @staticmethod
    def custom_sort(size):
        if size[:-1].isdigit():
            return int(size[:-1]), size[-1]
        else:
            return float("inf"), size

    @staticmethod
    def prioritize_sizes(n):
        knickers_dict = {
            "XS": 1,
            "S": 2,
            "M": 3,
            "L": 4,
            "XL": 5,
        }

        knickers = []
        bras = []
        for size in n:
            if size in knickers_dict:
                knickers.append(size)
            else:
                bras.append(size)

        knickers.sort(key=lambda x: knickers_dict[x])

        return knickers + bras

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        filter_selections = {
            "category": self.data.getlist("category") if self.data else [],
            "cut": self.data.getlist("cut") if self.data else [],
            "size": self.data.getlist("size") if self.data else [],
            "color": self.data.getlist("color") if self.data else [],
        }

        def get_filtered_queryset(base_qs, excluded_fields, mappings):
            qs = base_qs
            for field_name, values in filter_selections.items():
                print("field name", field_name, values)
                if values and field_name != excluded_fields:
                    filter_kwargs = {mappings[field_name]: values}
                    qs = qs.filter(**filter_kwargs)
                    print("qs, mappings:", mappings, field_name, qs)
            return qs

        category_mappings = {
            "cut": "products__short_description__in",
            "size": "products__inventory__size__in",
            "color": "products__variants__color__name__in",
        }

        size_mappings = {
            "category": "product__category__name__in",  # Jde přes product k názvu kategorie
            "cut": "product__short_description__in",  # Jde přes product ke střihu
            "color": "product__variants__color__name__in",
        }

        cut_mappings = {
            "category": "category__name__in",
            "size": "inventory__size__in",
            "color": "variants__color__name__in",
        }

        color_mappings = {
            "cut": "product__short_description__in",
            "size": "product__inventory__size__in",
            "category": "product__category__name__in",
        }

        # if category
        category_qs = get_filtered_queryset(
            Category.objects.all(), "category", category_mappings
        )

        # if sizes
        size_qs = get_filtered_queryset(Inventory.objects.all(), "size", size_mappings)

        # if cut # remove cele sety cuts
        cuts_qs = get_filtered_queryset(
            Product.objects.exclude(category=4).filter(active=True), "cut", cut_mappings
        )
        # if color
        color_qs = get_filtered_queryset(
            ProductVariant.objects.all(), "color", color_mappings
        )

        print("color_qs", color_qs)
        try:
            size_qs = size_qs.distinct()
            size_qs = size_qs.values_list("size")
            letters_only = [size[0].strip("()") for size in size_qs if size[0]]
            sorted_sizes = sorted(letters_only, key=self.custom_sort)
            resorted_sizes = self.prioritize_sizes(sorted_sizes)
            size_choices = [(size, size) for size in resorted_sizes]

            available_colors = color_qs.values_list("color__name", flat=True).distinct()
            color_choices = [(color, color) for color in available_colors]

            cuts_all = cuts_qs.values_list("short_description").distinct()
            cuts_letters_only = [x[0].strip("()") for x in cuts_all if x[0]]
            cuts_all_list = sorted(list(set(cuts_letters_only)))
            cuts_all_list = [(i, i) for i in cuts_all_list]

            # categories = Category.objects.all()
            categories = category_qs.values_list("name").distinct()
            categories = [name[0].strip("()") for name in categories]
            categories = [(i, i) for i in categories]

        except ValueError as e:
            print("error type of e", e)
            categories = []

        
        self.fields["color"] = forms.MultipleChoiceField(
            widget=forms.CheckboxSelectMultiple(attrs={"class": "color-options"}),
            choices=color_choices,
            initial=self.data.getlist("color") if self.data else [],
            label="Barva",
            required=False,
        )

        self.fields["size"] = forms.MultipleChoiceField(
            widget=forms.CheckboxSelectMultiple(attrs={"class": "size-options"}),
            choices=size_choices,
            initial=self.data.getlist("size") if self.data else [],
            label="Velikost",
            required=False,
        )

        self.fields["sort_by_price"] = forms.MultipleChoiceField(
            widget=forms.CheckboxSelectMultiple,
            choices=self.sorting_choices,
            label="Radit podle",
            required=False,
        )

        self.fields["zpusob_vyroby"] = forms.MultipleChoiceField(
            widget=forms.CheckboxSelectMultiple,
            choices=self.zpusob_vyroby_choices,
            label="Zpusob vyroby",
            required=False,
        )

        self.fields["cut"] = forms.MultipleChoiceField(
            widget=forms.CheckboxSelectMultiple(attrs={"class": "cut-options"}),
            choices=cuts_all_list,
            initial=self.data.getlist("cut") if self.data else [],
            label="Volba střihu",
            required=False,
        )

        self.fields["category"] = forms.MultipleChoiceField(
            widget=forms.CheckboxSelectMultiple(attrs={"class": "category-options"}),
            choices=categories,
            initial=self.data.getlist("category") if self.data else [],
            label="Volba kategorie",
            required=False,
        )


class CreateSetForm(forms.Form):

    name = forms.CharField(
        label="Vaše jméno",
        max_length=50,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    surname = forms.CharField(
        label="Vaše příjmení",
        max_length=50,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    email = forms.EmailField(
        max_length=50,
        validators=[EmailValidator()],
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Email, který bežně používáte...",
            }
        ),
    )
    # opravit
    birthday = forms.DateField(
        label="Kdy jste se narodila?",
        widget=forms.DateInput(attrs={"class": "form-control"}),
    )

    hair_color = forms.ChoiceField(
        choices=[(i, i) for i in range(1, 9)],
        label="Jakou máte barvu vlasů:",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    skin_color = forms.ChoiceField(
        choices=[(i, i) for i in range(1, 7)],
        label="Který odstín kůže na obrázku je nejvíce podobný té vaší:",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    color_tone = forms.ChoiceField(
        choices=[
            (i, i)
            for i in [
                "Neutrální barvy (černá, bílá, béžová)",
                "Pastelové tóny (růžová, světlé modrá, levandule)",
                "Tmavší tóny (tmavě modrá, smaragdová, bordo)",
                "Výrazné barvy (červená, lavandule, tyrkysová)",
            ]
        ],
        label="Jaký je váš oblíbený barevný odstín, ve kterém se cítíte nejlépe?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    colors_to_avoid = forms.ChoiceField(
        choices=[(i, i) for i in ["Neexistují", "Jiné"]],
        label="Existují barvy, kterým se snažíte vyhýbat?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    other_colors = forms.CharField(
        label="Jiné barvy, kterým se snažíte vyhýbat:",
        required=False,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "kterou nikdy nevyberete na spodní prádlo...",
            }
        ),
    )

    def set_other_colors(self):
        colors_to_avoid = self.cleaned_data.get("colors_to_avoid", None)

        if colors_to_avoid != "Jiné":
            self.cleaned_data["other_colors"] = "-"

    design_preferences = forms.ChoiceField(
        choices=[
            (i, i)
            for i in [
                "Jednoduchý a elegantní",
                "S decentními vzory",
                "S výraznými vzory a detaily",
            ]
        ],
        label="Máte raději jednoduchý a elegantní design, nebo preferujete spodní prádlo s výraznými vzory a detaily?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    overall_fitness = forms.ChoiceField(
        choices=[
            (i, i)
            for i in [
                "Ano, je to pro mě důležité",
                "Někdy, záleží na příležitosti",
                "Ne, spodní prádlo je pro mě samostatným prvkem",
            ]
        ],
        label="Když si vybíráte spodní prádlo, berete v potaz, jak ladí s vaším běžným oblečením?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    individual_cut = forms.ChoiceField(
        choices=[
            (i, i)
            for i in [
                "Pohodlí má pro mě prioritu",
                "Obojí, ideálně kombinace pohodlí a stylu",
                "Styl je pro mě klíčový",
            ]
        ],
        label="Je pro vás důležitý pohodlný střih, nebo upřednostňujete spodní prádlo, které zdůrazňuje váš individuální styl?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    knickers_cut = forms.ChoiceField(
        choices=[(i, i) for i in ["Brazilky", "Tanga", "Slipy"]],
        label="Který střih kalhotek je pro Vás nejpohodlnější?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    bra_cut = forms.ChoiceField(
        choices=[
            (i, i)
            for i in [
                "Podprsenka s kosticemi",
                "Podprsenka bez kostic",
                "Podprsenka s výrazným střihem",
            ]
        ],
        label="Který střih podprsenky poskytuje komfortní nošení?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    activities = forms.ChoiceField(
        choices=[
            (i, i)
            for i in [
                "Každodenní nošení",
                "Při sportovních aktivitách",
                "Speciální příležitosti",
            ]
        ],
        label="V jakých příležitostech nosíte spodní prádlo nejčastěji?",
        widget=forms.Select(attrs={"class": "form-control"}),
    )

    preferred_details = forms.CharField(
        required=False,
        label="Existují nějaké specifické vlastnosti nebo detaily, na které jste zvyklá a které byste chtěla u vysněného setu? (volná odpověď)",
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Oceníme každé slovo..."}
        ),
    )

    gdpr_consent = forms.BooleanField(
        label="Souhlas se zpracováním osobních údajů.",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    newsletter_consent = forms.BooleanField(
        label="Souhlas s odebíráním newsletteru.",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    """
Pak tlačítko odeslat. + tlačítko souhlas se zpracováním osobních údajů, tlačítko s odebráním newslatter (oba jsou povinné zaškrtnout)
(Logo a poděkování) Děkujeme za vyplnění dotazníku! Vaše odpověď bude pečlivě zpracována a dostanete ve výsledku zašleme Vám na email nabídku setu o kterých jste snili . Do 2 pracovních dnů dostanete na email svůj vysněný set. 
"""


"""Pod jméno, příjmení, e-mail atd, musí být polyčko pro “Popište o který set byste měla zájem?” A pak odeslat"""


class MappingSetNaMiruForm(forms.Form):
    captcha = ReCaptchaField()

    name = forms.CharField(
        label="Vaše jméno",
        max_length=50,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    surname = forms.CharField(
        label="Vaše příjmení",
        max_length=50,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    email = forms.EmailField(
        max_length=50,
        validators=[EmailValidator()],
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Email, který bežně používáte...",
            }
        ),
    )
    number = forms.CharField(
        label="Vaše telefonní číslo",
        max_length=50,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    set_selection = forms.CharField(
        label="Tady se můžete zeptat na cokoli",
        max_length=50,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "sem vepište set, který jste vybrala, požadavky, nebo otázky...",
            }
        ),
    )
    gdpr_consent = forms.BooleanField(
        label="Souhlas se zpracováním osobních údajů",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    newsletter_consent = forms.BooleanField(
        label="Souhlas s odebíráním newsletteru",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    """
Pak tlačítko odeslat. + tlačítko souhlas se zpracováním osobních údajů, tlačítko s odebráním newslatter (oba jsou povinné zaškrtnout)
(Logo a poděkování) Děkujeme za vyplnění dotazníku! Vaše odpověď bude pečlivě zpracována a dostanete ve výsledku zašleme Vám na email nabídku setu o kterých jste snili . Do 2 pracovních dnů dostanete na email svůj vysněný set. 
"""


from django import forms
from django.core.validators import EmailValidator
from django_recaptcha.fields import ReCaptchaField


class SubscribeForm(forms.Form):
    captcha = ReCaptchaField()

    email = forms.EmailField(
        max_length=50,
        validators=[EmailValidator()],
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Vložte Váš email, který bežně používáte...",
            }
        ),
    )
