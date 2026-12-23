"""Hand-written cases: exact spans the font must paint, and text it must leave alone."""
import sys
from shape import spans, tags, glyphs
A, P, C, I, D, S, U = "address", "person", "contact", "identifier", "date", "secret", "url"
YES = [
 # dates, secrets, URLs, account numbers
 ("The meeting is on 2024-09-15.", [(D, "2024-09-15")]),
 ("Delivery: September 15, 2024", [(D, "September 15, 2024")]),
 ("at 2024-08-26T02:34:44Z", [(D, "2024-08-26T02:34:44Z")]),
 ("am 24. Oktober 2025 um 18 Uhr", [(D, "24. Oktober 2025")]),
 ("Password: Hope2025!", [(S, "Hope2025!")]),
 ("Das Passwort lautet Sonne#77.", [(S, "Sonne#77")]),
 ("export KEY=sk-abcdefghijklmnop1234", [(S, "sk-abcdefghijklmnop1234")]),
 ("| **PIN** | 8876 |", [(S, "8876")]),
 ("the cookie sid=ab12cd34; Path=/; HttpOnly", [(S, "sid=ab12cd34; Path=/; HttpOnly")]),
 ("see https://example.com/a?b=1, ok", [(U, "https://example.com/a?b=1")]),
 ("Visit www.example.de.", [(U, "www.example.de")]),
 ("Customer ID: CUS092831.", [(I, "CUS092831")]),
 ("| Employee ID      | 002318 |", [(I, "002318")]),
 ("Your account number is C72365849 now", [(I, "C72365849")]),
 ("Kundennummer: 4711-2205", [(I, "4711-2205")]),
 ("license plate TR51 OXJ", [(I, "TR51 OXJ")]),
 ("MAC 49:FD:EE:1A:3C:7B at 13:03:30", [(I, "49:FD:EE:1A:3C:7B")]),
 ("Dear Raed Perryman,", [(P, "Raed Perryman")]),
 ("First Name: Eliezer", [(P, "Eliezer")]),
 # company legal notices: small towns, a postcode line on its own, D- prefixes, short switchboards
 ("88499 Riedlingen", [(A, "88499 Riedlingen")]),
 ("Musterstraße 5, 88499 Riedlingen", [(A, "Musterstraße 5, 88499 Riedlingen")]),
 ("Wir sitzen in 88499 Riedlingen, nahe Biberach.", [(A, "88499 Riedlingen")]),
 ("88400 Biberach an der Riß", [(A, "88400 Biberach an der Riß")]),
 ("Beispielweg 3, D-72393 Burladingen", [(A, "Beispielweg 3, D-72393 Burladingen")]),
 ("Musterallee 78 - 84", [(A, "Musterallee 78 - 84")]),
 ("Postfach 61 04 07", [(A, "Postfach 61 04 07")]),
 ("Telefon: 040 1234-0", [(C, "040 1234-0")]),
 ("Fax +49 (0) 7571 - 123 -166", [(C, "+49 (0) 7571 - 123 -166")]),
 ("E-Mail: info(at)example.de", [(C, "info(at)example.de")]),
 ("dpo[at]example[dot]com", [(C, "dpo[at]example[dot]com")]),
 ("Dr. Hans-Christian von Beispiel", [(P, "Dr. Hans-Christian von Beispiel")]),
 ("Otto Muster GmbH", []),
 # Canada, Ireland, Australia, Netherlands
 ("22 St. Clair Avenue East, Toronto, M4T 2S3", [(A, "22 St. Clair Avenue East, Toronto, M4T 2S3")]),
 ("Dublin 4, D04 TR29", [(A, "Dublin 4, D04 TR29")]),
 ("333 George Street, Sydney NSW 2000", [(A, "333 George Street, Sydney NSW 2000")]),
 ("Groest 106, 1211 EE Hilversum", [(A, "Groest 106, 1211 EE Hilversum")]),
 ("One Park Lane, Leeds, LS3 1EP", [(A, "One Park Lane, Leeds, LS3 1EP")]),
 # Germany, Austria, Switzerland
 ("Ich wohne in der Hauptstraße 12a, 10115 Berlin.", [(A, "Hauptstraße 12a, 10115 Berlin")]),
 ("Unter den Linden 77, 10117 Berlin", [(A, "Unter den Linden 77, 10117 Berlin")]),
 ("Karl-Marx-Allee 34 ist gesperrt", [(A, "Karl-Marx-Allee 34")]),
 ("Straße des 17. Juni 135, 10623 Berlin", [(A, "Straße des 17. Juni 135, 10623 Berlin")]),
 ("Am Markt 5, 28195 Bremen", [(A, "Am Markt 5, 28195 Bremen")]),
 ("An der Alster 42", [(A, "An der Alster 42")]),
 ("Berliner Str. 8, 60311 Frankfurt am Main", [(A, "Berliner Str. 8, 60311 Frankfurt am Main")]),
 ("Goethestr. 3-5", [(A, "Goethestr. 3-5")]),
 ("bin gerade in der hauptstraße 5", [(A, "hauptstraße 5")]),
 ("GOETHESTRASSE 7, 80336 MÜNCHEN", [(A, "GOETHESTRASSE 7, 80336 MÜNCHEN")]),
 ("Kärntner Straße 21, 1010 Wien", [(A, "Kärntner Straße 21, 1010 Wien")]),
 ("Bahnhofstrasse 45, 8001 Zürich", [(A, "Bahnhofstrasse 45, 8001 Zürich")]),
 ("Postfach 1234", [(A, "Postfach 1234")]),
 ("80331 München", [(A, "80331 München")]),
 ("Herr Dr. Müller wohnt am Lindenweg 4.", [(P, "Herr Dr. Müller"), (A, "Lindenweg 4")]),
 # UK
 ("10 Downing Street, London SW1A 2AA", [(A, "10 Downing Street, London SW1A 2AA")]),
 ("221B Baker Street", [(A, "221B Baker Street")]),
 ("Flat 3, 14 St John's Road, Bristol BS8 2EX", [(A, "Flat 3, 14 St John's Road, Bristol BS8 2EX")]),
 ("5 The Drive, Hove", [(A, "5 The Drive, Hove")]),
 ("They live on Abbey Road now", [(A, "Abbey Road")]),
 ("12 High Street, Oxford OX1 4DB", [(A, "12 High Street, Oxford OX1 4DB")]),
 ("my postcode is EC1A 1BB", [(A, "EC1A 1BB")]),
 ("48 Tottenham Court Road", [(A, "48 Tottenham Court Road")]),
 # US
 ("1600 Pennsylvania Avenue NW, Washington, DC 20500", [(A, "1600 Pennsylvania Avenue NW, Washington, DC 20500")]),
 ("350 5th Ave, New York, NY 10118", [(A, "350 5th Ave, New York, NY 10118")]),
 ("123 N. Main St., Apt 4B, Springfield, IL 62704", [(A, "123 N. Main St., Apt 4B, Springfield, IL 62704")]),
 ("1 Apple Park Way, Cupertino, CA 95014", [(A, "1 Apple Park Way, Cupertino, CA 95014")]),
 ("P.O. Box 456, Austin, TX 78701-1234", [(A, "P.O. Box 456, Austin, TX 78701-1234")]),
 ("742 Evergreen Terrace", [(A, "742 Evergreen Terrace")]),
 ("im at 123 main st rn", [(A, "123 main st")]),
 ("2200 Martin Luther King Jr. Blvd", [(A, "2200 Martin Luther King Jr. Blvd")]),
 ("950 West Van Buren Street", [(A, "950 West Van Buren Street")]),
 ("8 St Giles' Street", [(A, "8 St Giles' Street")]),
 ("105 West First Street", [(A, "105 West First Street")]),
 ("Große Bleichen 31, 20354 Hamburg", [(A, "Große Bleichen 31, 20354 Hamburg")]),
 ("Kleine Alexanderstraße 2, 10178 Berlin", [(A, "Kleine Alexanderstraße 2, 10178 Berlin")]),
 ("Bauerngasse 30, 90443 Nürnberg", [(A, "Bauerngasse 30, 90443 Nürnberg")]),
 ("69117 Heidelberg", [(A, "69117 Heidelberg")]),
 ("Lindenweg 3, 88316 Kleinhaslach", [(A, "Lindenweg 3, 88316 Kleinhaslach")]),
 # elsewhere
 ("12 rue de la Paix, 75002 Paris", [(A, "12 rue de la Paix, 75002 Paris")]),
 ("Calle de Alcalá 45, 28014 Madrid", [(A, "Calle de Alcalá 45, 28014 Madrid")]),
 ("Via Roma 10, 20121 Milano", [(A, "Via Roma 10, 20121 Milano")]),
 ("Prinsengracht 263, 1016 GV Amsterdam", [(A, "Prinsengracht 263, 1016 GV Amsterdam")]),
 # people
 ("John Smith called", [(P, "John Smith")]),
 ("ask Dr. Sarah O'Connor about it", [(P, "Dr. Sarah O'Connor")]),
 ("Will Smith will call", [(P, "Will Smith")]),
 ("Ludwig van Beethoven", [(P, "Ludwig van Beethoven")]),
 ("Frau Schmidt ist da", [(P, "Frau Schmidt")]),
 ("I saw Maria yesterday", [(P, "Maria")]),
 ("Mary J. Watson", [(P, "Mary J. Watson")]),
 # contact
 ("write to jane.doe+x@mail.example.co.uk.", [(C, "jane.doe+x@mail.example.co.uk")]),
 ("(415) 555-0132", [(C, "(415) 555-0132")]), ("call 415-555-0132!", [(C, "415-555-0132")]), ("+1 415 555 0132", [(C, "+1 415 555 0132")]),
 ("+49 (0)30 1234 5678", [(C, "+49 (0)30 1234 5678")]), ("0171 / 123 45 67", [(C, "0171 / 123 45 67")]), ("Tel. 030 12345678", [(C, "030 12345678")]),
 ("020 7946 0958", [(C, "020 7946 0958")]), ("07700 900123", [(C, "07700 900123")]), ("+33 6 12 34 56 78", [(C, "+33 6 12 34 56 78")]),
 # identifiers
 ("SSN 123-45-6789", [(I, "123-45-6789")]),
 ('SSN: 536 22 8145', [(I, '536 22 8145')]),
 ('My social security number is 536 22 8145.', [(I, '536 22 8145')]),
 ('SSN no. 536 22 8145', [(I, '536 22 8145')]), ('Account no.: 12345', [(I, '12345')]),
 ('SSN: 536228145', [(I, '536228145')]),
 ('**SSN:** 536 22 8145, born in Ohio', [(I, '536 22 8145')]),
 ('SSN: ***-**-8145', [(I, '***-**-8145')]),
 ('Applicant ***-**-8145 was approved', [(I, '***-**-8145')]),
 ('SSN: XXX-XX-8145', [(I, 'XXX-XX-8145')]),
 ('SSN •••-••-8145', [(I, '•••-••-8145')]),
 ('SSN: *** ** 8145', [(I, '*** ** 8145')]),
 ('SSN: *****8145', [(I, '*****8145')]),
 ('last four of SSN: 8145', [(I, '8145')]),
 ('The last 4 digits of your SSN are 8145.', [(I, '8145')]),
 ('SSN ending in 8145', [(I, '8145')]),
 ('SSN (last 4): 8145', [(I, '8145')]),
 ('65 170839 J 003', [(I, '65 170839 J 003')]),
 ('Sozialversicherungsnummer: 65 170839 J 003', [(I, '65 170839 J 003')]),
 ('SV-Nummer: 65170839J003', [(I, '65170839J003')]),
 ('SV-Nummer 65 170839 J 003', [(I, '65 170839 J 003')]),
 ('SV-Nr.: 65170839J003', [(I, '65170839J003')]),
 ('Meine SV-Nummer lautet 65 170839 J 003.', [(I, '65 170839 J 003')]),
 ('Steuer-ID: 12 345 678 901', [(I, '12 345 678 901')]),
 ('Steuer-ID 12345678901', [(I, '12345678901')]),
 ('SVNR: 1237 010180', [(I, '1237 010180')]),
 ("NI: QQ 12 34 56 C", [(I, "QQ 12 34 56 C")]), ("DE89 3704 0044 0532 0130 00", [(I, "DE89 3704 0044 0532 0130 00")]),
 ("GB82WEST12345698765432", [(I, "GB82WEST12345698765432")]), ("card 4242 4242 4242 4242 ok", [(I, "4242 4242 4242 4242")]), ("Amex 3782 822463 10005", [(I, "3782 822463 10005")]),
 ("from 91.23.45.67", [(I, "91.23.45.67")]),
 ("Login from 8.8.8.8 today", [(I, '8.8.8.8')]),
 ("Login from 91.23.45.67 today", [(I, '91.23.45.67')]),
 ("Login from 1.2.3.255 today", [(I, '1.2.3.255')]),
 ("Login from 172.15.0.1 today", [(I, '172.15.0.1')]),
 ("Login from 172.32.0.1 today", [(I, '172.32.0.1')]),
 ("Login from 192.169.1.1 today", [(I, '192.169.1.1')]),
 ("Login from 11.0.0.1 today", [(I, '11.0.0.1')]),
 ("Login from 100.200.250.249 today", [(I, '100.200.250.249')]),
 ("Server: 91.23.45.67:8080", [(I, "91.23.45.67")]),
 ("2001:db8:85a3::8a2e:370:7334", [(I, "2001:db8:85a3::8a2e:370:7334")]),
 ("DOB: 04/12/1988", [(D, "04/12/1988")]), ("geboren am 3. März 1990", [(D, "3. März 1990")]), ("born on March 5, 1990", [(D, "March 5, 1990")]),
]
NO = """Will you be there in May?
The Supreme Court heard 9 cases in 2024.
I ran 5 miles down the road to the park.
In 2024 Berlin grew by 2 percent.
We need 12 Google Drive licences.
My M1 2GB laptop is slow.
Spring 2024 was warm, String 5 broke.
Version 1.2.3 shipped at 10:30.
The total was $1,234,567.89 in Q3.
Order 000123 has 3 items.
Am Montag 5 Termine, im Kapitel 3 und im Jahr 2024.
Der Arbeitsplatz 5 ist frei.
Mark this as done and grant access.
Grace period ends Monday.
The street was quiet and the drive was long.
Turn left at the next street.
She said hope is a good thing, may it last.
Chapter 12 covers street design.
Ping @sam about it
On 5 May we met 20 people from Paris.
Er hat 3 Kinder und 12 Bücher.
Das kostet 1.299,00 Euro.
Engineering 101 and Digital 5 are courses.
Quartal 3 lief gut, Hintergrund 2 nicht.
We sold 1,234 units, up 12%.
10000 Schritte am Tag
Die 25000 Euro kamen an.
My Oura Ring says I slept well.
Ask Claude or Alexa about it.
Two weeks later the MP3 was gone.
Track every Route Tracking session.
Growth was + 12 points in 2024.
The 1000 US stores closed in Jan.
Apple Inc. and Siemens AG agreed.
Dogs, cats, One Direction and more.
Riedlingen liegt an der Donau.
Your password is required to continue.
Never share your PIN with anyone.
The token is valid for 24 hours.
In 2024 we moved.
See you in May.
Product Name: Wireless Speaker
Dear Customer,
Please enter your account number below.
536 22 8145
We sold 536 22 8145 times.
12 345 678 901
The SSN rules changed in 2024.
Your SSN in 2024
Never share your SSN or the last four digits.
SSN: ***-**-****
Room XXX-XXX-12
Rated ***** 2024 by guests
Die SV-Nummer steht auf dem Ausweis.
256.1.1.1
1.2.3.256
1.256.3.4
999.999.999.999
300.10.20.30
01.02.03.04
127.0.0.1
127.0.0.1:3000
0.0.0.0
10.0.0.1
192.168.1.1
192.168.178.1
IP address: 192.168.100.200
172.16.0.1
172.31.255.254
169.254.10.20
255.255.255.0
localhost:3000
http://localhost:3000/login
http://127.0.0.1:8080
http://192.168.1.1/admin
::1
fe80::1ff:fe23:4567:890a
fd12:3456:789a:1::1
version v1.2.3.4""".splitlines()
bad = 0
for t, want in YES + [(t, []) for t in NO]:
    got = spans(t)
    if got != want: bad += 1; print("FAIL", repr(t), "\n   want", want, "\n   got ", got)
# Privacy Sans Redacted, and ss01 in the normal font, must cover exactly the underlined characters and nothing else
for t in [t for t, _ in YES] + NO:
    want = [i for i, k in enumerate(tags(t)) if k != "-"]
    for red, feat in ((True, None), (False, {"ss01": True})):
        got = [c for g, c, _ in glyphs(t, red, feat) if g.startswith("_bar")]
        if got != want: bad += 1; print("FAIL bars", repr(t), red)
for red in (True, False):   # switching dates off uncovers dates only
    g_ = [c for g, c, _ in glyphs("SSN 123-45-6789 on 2024-09-15", red, {"ss01": True, "ss06": True}) if g.startswith("_bar")]
    if g_ != list(range(4, 15)): bad += 1; print("FAIL ss06 with bars", red, g_)
n = len(YES) + len(NO); print(f"{n - bad}/{n} cases pass"); sys.exit(bool(bad))
