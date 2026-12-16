// Balayage des codes NEC pour la boule lumineuse Magicball (Lumino).
// Module IR « capteur d'obstacle » : il génère lui-même la porteuse 38 kHz,
// l'Uno ne fait qu'activer la broche EN (D3, active à l'état HAUT) au rythme NEC.
//
// Moniteur série à 115200 bauds :
//   p : pause / reprise
//   en pause : + renvoie le code suivant, - le code précédent, = renvoie le code actuel

const int EN_PIN = 3;

// Les deux premiers octets de la trame NEC (adresse), envoyés tels quels.
// {0x00,0xFF} : adresse standard 0x00 (télécommandes RGB 44 touches)
// {0x00,0xEF} : adresse étendue 0xEF00 (télécommandes RGB 24 touches)
// {0x00,0x7F} : adresse étendue 0x7F00
const uint8_t ADRESSES[][2] = { {0x00, 0xFF}, {0x00, 0xEF}, {0x00, 0x7F} };
const int NB_ADR = sizeof(ADRESSES) / sizeof(ADRESSES[0]);
const unsigned long PAS_MS = 400;

int adr = 0;
int cmd = 0;
bool pause = false;

void mark(unsigned int us)  { digitalWrite(EN_PIN, HIGH); delayMicroseconds(us); }
void space(unsigned int us) { digitalWrite(EN_PIN, LOW);  delayMicroseconds(us); }

void envoyerOctet(uint8_t b) {
  for (uint8_t i = 0; i < 8; i++) {      // bit de poids faible en premier
    mark(560);
    space((b & 1) ? 1690 : 560);
    b >>= 1;
  }
}

void envoyerNEC(uint8_t a0, uint8_t a1, uint8_t c) {
  noInterrupts();                        // évite que l'horloge de millis() décale les durées
  mark(9000);
  space(4500);
  envoyerOctet(a0);
  envoyerOctet(a1);
  envoyerOctet(c);
  envoyerOctet(~c);
  mark(560);
  space(0);
  interrupts();
}

void afficherEtEnvoyer() {
  uint16_t adr16 = ADRESSES[adr][0] | (ADRESSES[adr][1] << 8);
  Serial.print("Adresse 0x"); Serial.print(adr16, HEX);
  Serial.print("  commande 0x"); Serial.println(cmd, HEX);
  envoyerNEC(ADRESSES[adr][0], ADRESSES[adr][1], cmd);
}

void avancer(int pas) {
  cmd += pas;
  if (cmd > 255) { cmd = 0; adr = (adr + 1) % NB_ADR; }
  if (cmd < 0)   { cmd = 255; adr = (adr - 1 + NB_ADR) % NB_ADR; }
}

void setup() {
  pinMode(EN_PIN, OUTPUT);
  digitalWrite(EN_PIN, LOW);
  Serial.begin(115200);
  Serial.println("Balayage NEC - 'p' pause/reprise, en pause : + - =");
  delay(1000);
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'p') {
      pause = !pause;
      Serial.println(pause ? "-- PAUSE --" : "-- REPRISE --");
    } else if (pause && c == '+') { avancer(1);  afficherEtEnvoyer(); }
    else if (pause && c == '-')   { avancer(-1); afficherEtEnvoyer(); }
    else if (pause && c == '=')   { afficherEtEnvoyer(); }
  }
  if (pause) return;

  afficherEtEnvoyer();
  avancer(1);
  if (cmd == 0 && adr == 0) Serial.println("== Balayage complet, on recommence ==");
  delay(PAS_MS);
}
