# King's Hospital Colombo — Sample Call (Department Routing, Sinhala)

Illustrates the "route" bucket (proposal Section 4.1/5.2): the AI performs
no booking logic at all — it identifies the right department and hands off
via simulated PBX extension mapping.

**දිනය:** 2026 අගෝස්තු 14

---

**නියෝජිතයා:** ආයුබෝවන්, මෙය King's Hospital Colombo. මෙම ඇමතුම
ස්වයංක්‍රීය නියෝජිතයෙකු විසින් පටිගත කරනු ලැබිය හැක, ඕනෑම වේලාවක
පුද්ගලයෙකු වෙත මාරු වීමට ඔබට ඉල්ලා සිටිය හැක. අද ඔබට කුමන ආකාරයෙන් උදව්
කළ හැකිද?

**ඔබ:** මට හෘද රෝග විශේෂඥ වෛද්‍යවරයෙකු හමුවෙන්න ඕන.

**නියෝජිතයා:** *(`route_to_department("cardiology")` ඇමතීම, "Cardiology"
extension 301 ට ගැලපේ — කිසිදු ලබා ගත හැකි බව පරීක්ෂාවක් හෝ වෙන් කිරීමක්
සිදු නොකරයි)*
හොඳයි, මම ඔබව Cardiology අංශයට (extension 301) දැන් මාරු කරමි.

*[ඇමතුම extension 301 වෙත මාරු කරනු ලැබේ — මෙතැන් සිට රැඳී සිටින්නේ මිනිසෙකි]*

---

Dashboard effect: one call logged with `outcome=routed`,
`routed_to=Cardiology`, `language=si`, and a `route` event. Note the AI
never checked doctor availability or booked anything — that's the deliberate
scope boundary (Section 4.3).
