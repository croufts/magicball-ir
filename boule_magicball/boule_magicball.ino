// Écrit le texte de la boule magicball IR (Lumino, 1998) sans sa télécommande MB-1.
// Module IR « capteur d'obstacle » : EN -> D3 (actif haut), + -> 5 V, GND -> GND ; posé sur le haut du globe, LED vers l'axe.
// Moniteur série 115200 bauds : taper le texte (minuscules, chiffres, espaces) puis Entrée.
const uint16_t DEMI = 667;                      // demi-bit (µs)

void porteuse(bool on) {                        // porteuse 28 kHz sur D3 (OC2B) par le Timer2
  if (on) { TCNT2 = 0; TCCR2A |= _BV(COM2B1); }
  else { TCCR2A &= ~_BV(COM2B1); PORTD &= ~_BV(3); }
}

void trame(uint8_t code) {                      // pré-impulsion, silence, bit de départ + 8 bits biphase, poids fort d'abord
  noInterrupts();
  porteuse(1); delayMicroseconds(DEMI); porteuse(0); delayMicroseconds(4333);
  uint16_t bits = 0x100 | code;
  for (int8_t i = 8; i >= 0; i--) {
    bool b = (bits >> i) & 1;                   // « 1 » = porteuse puis silence
    porteuse(b); delayMicroseconds(DEMI);
    porteuse(!b); delayMicroseconds(DEMI);
  }
  porteuse(0);
  interrupts();
}

void touche(uint8_t code) {                     // deux trames : une seule se perd parfois, la répétition est ignorée
  if (code == 0x04) return;                     // F4 jamais : F4 puis 3 ou 4 coupe le récepteur IR
  trame(code); delay(100); trame(code); delay(1500);
}

uint8_t code(char c) {
  if (c >= 'A' && c <= 'Z') c += 32;
  if (c >= 'a' && c <= 'z') return c - 0x20;   // 0x41-0x5A s'affichent en minuscules
  if ((c >= '0' && c <= '9') || c == ' ') return c;
  return 0;
}

void ecrire(const char *texte) {
  const char pin[] = "8196";                    // super-PIN du fabricant
  touche(0x01);                                 // F1 : demande de PIN
  for (const char *p = pin; *p; p++) touche(*p);
  touche(0x05);                                 // F5 : mode saisie, curseur au début
  touche(0x24); touche(0x25);                   // sélection jusqu'à la fin puis effacement
  for (const char *p = texte; *p; p++) if (code(*p)) touche(code(*p));
  for (uint8_t i = 0; i < 3; i++) touche(' '); // séparation entre deux tours
  touche(0x01);                                 // F1 : enregistre et relance le défilement
}

void setup() {
  pinMode(3, OUTPUT); porteuse(0);
  OCR2A = 70; OCR2B = 35;                       // 16 MHz / 8 / 71 = 28,2 kHz, rapport 50 %
  TCCR2A = _BV(WGM21) | _BV(WGM20); TCCR2B = _BV(WGM22) | _BV(CS21);
  Serial.begin(115200);
  Serial.println("Texte a ecrire ?");
}

char ligne[200]; uint8_t n = 0;
void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (n) { ligne[n] = 0; n = 0; Serial.print("Ecriture : "); Serial.println(ligne); ecrire(ligne); Serial.println("Fini"); }
    } else if (n < sizeof(ligne) - 1) ligne[n++] = c;
  }
}
