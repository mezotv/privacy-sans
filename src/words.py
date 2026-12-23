"""Token lexicon. WORDS maps (word, needs a capital) -> class. Earlier entries win, capitalised readings beat any-case ones."""
import pathlib
LEX = pathlib.Path(__file__).parent.parent / "lexicon"
load = lambda n: (LEX / f"{n}.txt").read_text(encoding="utf8").split("\n")[:-1]
WORDS = {}
def put(cls, words, caps=True):
    for w in words.split() if isinstance(words, str) else words: WORDS.setdefault((w.lower(), caps), cls)
def low(cls, words):  # any case
    put(cls, words, False)
def both(cls, words): put(cls, words, False); put(cls, [w for w in words.split() if len(w) > 1])

# exact upper-case tokens: US states
EXACT = {s: "STAB" for s in "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split()}
EXACT |= {"PO": "POB"} | {s: "AUS" for s in "NSW VIC QLD TAS".split()}

# German prepositions that start street names
put("GPB", "Am Im Zum Zur Beim")
put("GPA", "An In Auf Unter Hinter Vor Bei")
put("DIR", "N S E W NE NW SE SW North South East West Northeast Northwest Southeast Southwest Upper Lower Great Little Old New Eerste Tweede Derde Vierde Nieuwe Oude Korte Oudezijds Nieuwezijds")
put("GADJ", "Alte Alter Altes Große Großer Kleine Neue Neuer Neuen Obere Untere Innere Äußere Oberer Unterer Neues Kleiner Kleines Großes Lange Langer Hohe Hoher Tiefer Linke Rechte Innerer Äußerer Hintere Vordere Kurze Kurzer Breite Breiter Schöne Erste Zweite Dritte Vierte Hohes")
put("ORD", "First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh Twelfth")
low("BIS", "bis quater")
both("THE", "the"); put("ONE", "One Two Three Four Five Six Seven Eight Nine Ten"); put("DUB", "Dublin"); both("ANL", "an")
both("PART", "de la del della di du des le les van von der den dem zu zur ter ten el los las lo da dos al dei delle degli dello dell d l het op 't st. en am")
both("FUNC", """a an and or but if of in on at to for from by with as is are was were be been it its this that these those my our your his her their
we you he she they who what which when where why how no not yes so all any each every some one two three four five six seven eight nine ten next last first
do does did can could should would shall must have has had near per into onto over off out up down about after before since until than then there here
die das ein eine einer eines einem einen diese dieser dieses und oder aber mit ohne für bei nach aus ich du er sie es wir ihr mein meine sein seine
ist sind war waren hat haben nicht kein keine auch nur noch schon sehr wie was wer wo wann warum ja nein jede jeder jedes welche
et ou pour dans sur est sont y o con por para es son e per una uno un il gli""")
# form labels: "Student Name: ...", "Author: ...", "Address: ..."
both("NK", "name names"); put("DEAR", "Dear Hi Hello Hey Liebe Lieber Hallo"); put("DAY", "Mon Tue Wed Thu Fri")
put("NN", "Product Company Brand Project Business Event File User Hospital School Organization Course Plan Chemical Trade Model Team Department Store Domain Host Server Property Policy Program Campaign Vendor Bank")
put("NQ", "Full Middle Student Employee Patient Customer Client Guest Contact Applicant Member Recipient Sender Borrower Tenant Driver Owner Buyer Seller Instructor Teacher Parent Guardian Witness Beneficiary Cardholder Participant Vor- Nach-")
put("NK", "Vorname Nachname Familienname Surname Name:"); put("NW", "Author Investigator Physician Signature Signed Attn Attention Sincerely Regards Doctor: Prepared Approved Reviewed Provider Supervisor Manager Nurse Technician Clinician Coordinator")
put("ADK", "Address Adresse Anschrift")
low("LOW", "hbf")

put("AVE", "Avenue Ave Av Boulevard Blvd Bvd")
put("SFX", "Street Road Rd Lane Str.")
put("LANE", "Bishopsgate Aldgate Moorgate Ludgate Holborn Cheapside Piccadilly Whitehall Kingsway Haymarket Ln Alley Aly Crescent Cres Terrace Ter Highway Hwy Parkway Pkwy Expressway Freeway Turnpike Mews Cul-de-sac Esplanade Broadway Interstate")
low("LSFX", "st ave blvd rd ln")
low("LSFL", "street avenue road boulevard lane")
low("LADJ", "main high oak elm maple pine cedar church park station mill hill lake river washington lincoln baker king queen queens kings victoria spring market north south east west first second third fourth fifth sunset broad green london bridge school")
put("DRX", "Dr"); put("STX", "St Saint Sankt Sint")
put("GSX", "Markt Graben Marktplatz Rathausplatz Kirchplatz Bahnhofplatz Domplatz Schloßplatz Schlossplatz Dorfplatz Kurfürstendamm Ku'damm Zeil Tuchlauben")
put("SFXW", """Drive Court Ct Park Way Place Pl Plaza Square Sq Hill Hills Close Green Gardens Garden Gdns Grove Row Walk Circle Cir Trail Trl Loop Gate Rise View Yard
Wharf Bridge Heights Point Path Pike Run Pass Vale Mount Quay Parade Common Ridge Landing Crossing Bypass Quarter Approach Passage Wynd Steps Causeway Embankment Alley Marketplace Center Meadows Buildings Mansions Lawn Loan Homes Mall Circus Arcade Fields Entry Market Centre""")
put("RSN", "Route")
put("RS", """Ulitsa Ulica Ul Jalan Rua Rue Calle Carrer Avenida Avda Paseo Passeig Plaça Ronda Rambla Travesía Camino Viale Piazza Piazzale Corso Largo Vicolo Lungotevere Quai Allée Impasse Chemin Cours
Montée Faubourg Sentier Voie Strada Salita Borgo Galleria Carrera Glorieta Cuesta Clivo Cité Cour Parvis Porte Carrefour Piazzetta Gran""")
put("VIA", "Via")
low("RS", "cité cour passage place boulevard piazzetta rue calle carrer quai allée impasse chemin viale piazza")
put("GSW", "Straße Strasse Str Gasse Allee Chaussee Weg Platz Ufer Damm Steig Pfad Graben Markt")
put("GSWN", "Ring Tor Promenade Brücke Höhe Hof Wiese Mühle")   # only with a name before and a number after
low("GSW", "straße strasse str")
put("UNIT", "Apt Apartment Suite Ste Unit Flat Floor Room Fl Building Bldg Wohnung Whg Etage Stock Top Studio Office")
low("UNIT", "apt suite unit flat")
put("CWX", (LEX / "not_streets.txt").read_text().split() if (LEX / "not_streets.txt").exists() else [])
put("BOX", "Box"); put("POSTF", "Postfach Postbus Apartado")
put("JAN", "Jan")   # month or first name
put("MONTH", "January February March April June July August September October November December Januar Februar März Mai Juni Juli Oktober Dezember Jan Feb Mar Apr Jun Jul Aug Sep Sept Oct Nov Dec Okt Dez")
put("DAY", "Monday Tuesday Wednesday Thursday Friday Saturday Sunday Montag Dienstag Mittwoch Donnerstag Freitag Samstag Sonntag Today Tomorrow Yesterday")
put("CORP", "GmbH mbH AG KG KGaA Inc Ltd LLC LLP PLC Corp Limited")
put("TITLE", "Mr Mrs Ms Miss Mx Prof Professor Sir Madam Dame Herr Herrn Frau Mme Mlle Monsieur Madame Sr Sra Señor Señora Signor Signora Sig Dhr Mevr Mevrouw Meneer Doctor Rev Capt Sgt Lt")
both("BORN", "born dob birthday birthdate geboren geb geburtsdatum geburtstag")
put("BORN", "Birth"); both("BORN", "birth")
put("STNAME", """Alabama Alaska Arizona Arkansas California Colorado Connecticut Delaware Florida Hawaii Idaho Illinois Indiana Iowa Kansas Kentucky Louisiana Maine Maryland
Massachusetts Michigan Minnesota Mississippi Missouri Montana Nebraska Nevada Ohio Oklahoma Oregon Pennsylvania Tennessee Texas Utah Vermont Wisconsin Wyoming""")
put("CPRE", "San Santa Santo Sant Los Las Fort Bad Jr Sr")
# capitalised words that look like name parts but are not
put("STOP", """Supreme Google Microsoft Facebook Journal Chapter Version Page Figure Table Section Part Step Level Phase Type Class Grade Room Terminal
Kapitel Seite Abschnitt Tabelle Abbildung Raum Jahr Jahre Jahren Tag Tage Woche Monat Uhr Alter Teil Schritt Spiel Platz Fall Vergleich Durchschnitt Artikel Absatz Paragraph Anhang Nummer Nr
Quartal Halbjahr Sommer Winter Frühjahr Herbst Frühling Schnitt Bereich Moment Stand Team Vorjahr Finale Internet Unternehmen Haus Zimmer Ende Anfang Rahmen Laufe
Hintergrund Vordergrund Schlagzeile Arbeitsplatz Parkplatz Sitzplatz Spielplatz Stellplatz Arbeitsplätze Umweg Heimweg Ausweg Rückweg Hinweg Radweg Gehweg Fußweg Schulweg Einbahnstraße Autostraße
District Appeal Inc Ltd LLC GmbH AG Company Corp Senator Minister Agreement Internet Web Data Project Team""")
low("LOW", "spring")
put("CW", "Spring")
# roles, departments and headings of German legal notices
put("STOP", """Geschäftsführungsmitglied Vorstandsmitglied Vorstandsvorsitzender Vorstandsvorsitzende Aufsichtsratsvorsitzender Arbeitsdirektor Arbeitsdirektorin Finanzen Privatkunden
Geschäftskunden Kundenservice Kostenlos Verwaltungsgesellschaft Impressum Datenschutz Dokumentation Amtsgericht Registergericht Handelsregister Handelsregisternummer Umsatzsteuer Anschrift Postanschrift
Vertrieb Rabatt Telefax Personalwesen Rechtsabteilung Euro Dollar Punkte Schritte Kilometer Meter Menschen Einwohner Zuschauer Stück Mitarbeiter Kunden Personen""")
both("STOP", "string bring during offering earring wiring steering engineering monitoring nursing keyring")

names = set(load("first")) ; amb_ok = {w.lower() for w in """Alba Amber Amor Angel Aria Ariel Aura Aurora Autumn Beau Bo Brad Brandy Brit Carol Chad Chase Cole Coral Cord Crystal Daisy Dale Dawn Dean
Destiny Diamond Dirk Drew Earl Ebony Faith Flora Gene Glen Grace Hardy Harm Hazel Hector Holly Iris Ivy Jade Jasmine Jasper Jean Jet Jenny Josh Joy Kay Kent Lance Lily Luna Marina Marine Maxim Melody Mercy
Misty Molly Mona Morris Nick Norma Olive Pastor Patty Penny Pier Ray Raven Rich Robin Rose Rosemary Ruby Sally Sandy Sierra Sky Stella Sue Terry Tiffany Toby Tommy Troy Urban Valentine Viola Victor Wolf Warren Mason Parker Tanner Hunter Taylor Carter Cooper
Chester Lincoln Jordan Israel Chelsea India Asia Virginia Carolina Georgia Dakota Savannah Bailey Scott Logan Major Junior Royal King Prince Duke Baron Miles Rocky Buddy Sunny Happy Constance Patience Prudence Hope Charity Christian Kelly Shelby Lane Reed Wade Heath Clay Cliff Dusty Rusty Skip Tyler Forest Ford""".split()}
modal = {w.lower() for w in "Will Mark Grant Bill Art May June April Mark Pat Rob Sue Guy Frank Jack Gale Summer Star Song Else Edit Ale Ante Bas Gala Indy Lore Lot Mar Mare Mart Meta Nova Peer Sander Sol Sole Theres Till Kick Corona Floor August Job Che Demi Else Ina An Le Do My So In Ed Mel Max Page See Son Van Von Dell Man Rey Era Vita Pia Angel Silva Milan Jo Kai Ben-".split()}
drop = {w.lower() for w in "August Else Floor Ina-".split()}
common = {w.lower() for w in load("common")}
cities = set(load("city")); last = set(load("last")); lowc = {c.lower() for c in cities}; lowl = {c.lower() for c in last}
strong_first = set()
put("FNA", "Claude Alexa Casper")   # products as often as people: only with a surname
for n in sorted(names, key=str.lower):
    l = n.lower()
    if l in modal: put("FNX", [n])
    elif l in amb_ok: put("FNA", [n])
    elif l in lowc: put("FC", [n])
    else: put("FN", [n]); strong_first.add(l)
put("FN", load("first_us")); put("FN2", load("first_more"))
put("FNX", "Will Mark May Bill Grant Art")
put("ACITY", load("city_at_ch") + ["Wien", "Zürich", "Genf", "Genève", "Bern"])
big = {c.lower() for c in load("city_big")} - set("nice reading bath mobile orange essen enterprise independence".split())
notcity = (common & lowc) - big
put("SC", [w for w in last if w.lower() in lowc])
put("SN", last)
put("CITY", [c for c in cities if c.lower() not in notcity])
put("VCITY", load("town"))
put("CW", common)
put("CW", [w for (w, caps), c in WORDS.items() if c == "LADJ"])
put("CW", "Wall Main High Church Station Park")
put("CW", "Meet Send Ship Visit Call Email Contact Please Thanks Hello Hi Dear Hey Regards Order Invoice Address Name Phone Delivery Customer Our Take Turn Left Right Leave Parking Near Cross Along Across Down Off Down".split())

# Compound endings. S: a street on its own. W: needs a house number.
SUFFIXES = {w: "S" for w in "straße strasse str gasse allee chaussee".split()} | {w: "N" for w in "straat laan gracht".split()}
SUFFIXES |= {w: "W" for w in """weg platz ring ufer damm steig stieg pfad graben markt berg hof park tor brücke wall gürtel zeile garten feld kamp twiete kai promenade
hof wiese winkel gäßchen fleet schanze teich kloster boulevard passage glacis mühle höfe höfen bleiche bleichen insel lände stätte rain gässchen gässli brook horst höhe terrassen weide stieg stiege bastei steg grube eck lauben winkl zeil leite halde ried brink stiegen steige allmend quai rank deich anger acker bach busch grund tal wald see""".split()}
SUFFIXES |= {w: "V" for w in "plein kade dijk singel steeg burgwal plantsoen poort".split()}

# second half of a double first name: "Ann-Katrin", "Paul-Anton"
SUFFIXES |= {"-" + w: "F" for w in """anna anne anton barbara bastian bernd bernhard bettina charlotte christian christin christina christine christoph christophe claude daniel dieter dorit dorothee eberhard elisabeth erik ernst
eva felix florian franz frederik friedrich georg gerd günter günther hannes hans hanna heinrich heinz helena helene helga henning henrik hermann holger ingo jakob jan jens joachim jochen johann johannes jonas josef josé jürgen
kai karin karl kathrin katharina katrin klaus kristin lena lea leon lina linus lisa louis louise lotte ludwig luca luise lukas magdalena malte manuel marc marcel margarete maria marie mario markus martin martina mathias matthias max maximilian
michael michel nils olaf ole otto patrick paul paula peter philipp pierre rainer ralf richard robert roland rolf rosa rudolf sebastian sophie sofie stefan stephan susanne sven theo theresa thomas thorsten tim tobias tom torsten udo ulrich ursula uta ute uwe viktor viktoria volker walter werner wilhelm wolfgang yves""".split()}

# word -> bucket learned from Privacy Filter labels (see distill/): N name, M maybe a name, Z not a name,
# B usually right before a name, F usually right after one
_f = LEX / "learned.txt"
LEARNED = dict(l.split("\t") for l in _f.read_text(encoding="utf8").splitlines()) if _f.exists() else {}
# word ending -> n name-like, z not name-like, m neither; for capitalised words that no list knows
_f = LEX / "learned_endings.txt"
ENDINGS = dict(l.split("\t") for l in _f.read_text(encoding="utf8").splitlines()) if _f.exists() else {}
