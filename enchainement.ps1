# Enchaîne les familles de codes ; s'arrête dès qu'une chasse trouve un code (ligne TROUVE dans son journal).
Set-Location "A:\Projets\Boule lumineuse"
foreach ($f in @("sirc12", "uart1", "nec64", "samsung64")) {
    python chasseur.py $f --nom "chasse_$f"
    if (Select-String -Path "captures\chasse_$f\journal.txt" -Pattern "TROUVE" -Quiet) { "ARRET : code trouvé en $f"; break }
}
"ENCHAINEMENT TERMINE"
