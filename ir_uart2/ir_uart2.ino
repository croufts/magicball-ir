// Émetteur série infrarouge v2 — chronométrage par Timer1 (0,5 µs) et capture simultanée du récepteur.
// EN (D3) actif HAUT = porteuse 38 kHz du module ; OUT (D2) = récepteur 38 kHz du module (actif BAS).
//
// Commande (115200 bauds) :
//   S <baud> <parité N|E|O> <bits> <stop> <pol 0|1> <écart_ms> <écoute_ms> <octets hex...>
// Réponse :
//   TX <n> ; RX <k> : <instant:niveau> ... (instants en µs depuis le début, fronts de D2 pendant ET après l'émission)
//   FIN
// Une ligne "Q" renvoie l'état de D2 pendant 200 ms (diagnostic).

const int EN_PIN = 3;     // PD3
const int OUT_PIN = 2;    // PD2
const int MAXF = 90;
uint32_t fT[MAXF];
uint8_t fV[MAXF];
int nf;
uint32_t base;            // en ticks de 0,5 µs, étendu à 32 bits
uint16_t dernierTCNT;
uint32_t etendu;

inline uint32_t maintenant() {            // compteur Timer1 étendu (appeler souvent : < 32 ms entre appels)
  uint16_t t = TCNT1;
  etendu += (uint16_t)(t - dernierTCNT);
  dernierTCNT = t;
  return etendu;
}

uint8_t prec;
inline void echantillon(uint32_t t) {
  uint8_t v = (PIND >> 2) & 1;
  if (v != prec) {
    prec = v;
    if (nf < MAXF) { fT[nf] = (t - base) / 2; fV[nf] = v; nf++; }
  }
}

// Hachage logiciel de EN par Timer2 (OC2B = D3) : impose la fréquence porteuse quel que soit
// le réglage du module. hachage = false -> EN simplement haut (porteuse propre du module).
bool hachage = false;
inline void porteuse(bool on) {
  if (hachage) {
    if (on) { TCNT2 = 0; TCCR2A |= _BV(COM2B1); }
    else { TCCR2A &= ~_BV(COM2B1); PORTD &= ~_BV(3); }
  } else {
    if (on) PORTD |= _BV(3); else PORTD &= ~_BV(3);
  }
}

// F <hz> [rapport_%] : 0 = pas de hachage ; sinon Timer2 en PWM rapide, TOP = OCR2A, prescaler 8
void reglerFrequence(char *l) {
  strtok(l, " ");
  long hz = atol(strtok(NULL, " "));
  char *t = strtok(NULL, " ");
  int rapport = t ? atoi(t) : 50;
  TCCR2A = 0; TCCR2B = 0; PORTD &= ~_BV(3);
  if (hz <= 0) { hachage = false; Serial.println("F 0"); Serial.println("FIN"); return; }
  uint16_t top = (uint16_t)(2000000L / hz) - 1;
  if (top > 255) top = 255;
  OCR2A = top;
  OCR2B = (uint8_t)((uint32_t)(top + 1) * rapport / 100);
  TCCR2A = _BV(WGM21) | _BV(WGM20);            // PWM rapide, sortie OC2B déconnectée au repos
  TCCR2B = _BV(WGM22) | _BV(CS21);              // TOP = OCR2A, prescaler 8
  hachage = true;
  Serial.print("F "); Serial.println(2000000L / (top + 1));
  Serial.println("FIN");
}

// émet une suite de niveaux (bits UART) avec un pas fixe, en échantillonnant D2 en continu
void emettreBits(const uint8_t *bits, int n, uint32_t pas, uint8_t pol) {
  uint32_t t = maintenant();
  for (int i = 0; i < n; i++) {
    porteuse(pol ? bits[i] : !bits[i]);
    uint32_t fin = t + pas;
    while ((int32_t)(maintenant() - fin) < 0) echantillon(etendu);
    t = fin;
  }
  porteuse(false);
}

void attendreEcoute(uint32_t ms) {
  uint32_t fin = maintenant() + ms * 2000UL;
  while ((int32_t)(maintenant() - fin) < 0) echantillon(etendu);
}

char ligne[480];
uint16_t n = 0;

// R <répétitions> <pause_ms> <durée1> <durée2> ... : durées en µs, alternance porteuse allumée / éteinte
void traiterBrut(char *l) {
  strtok(l, " ");
  int rep = atoi(strtok(NULL, " "));
  uint32_t pause = atol(strtok(NULL, " "));
  static uint16_t d[120];
  int nd = 0;
  char *tok;
  while ((tok = strtok(NULL, " ")) != NULL && nd < 120) d[nd++] = atol(tok);
  noInterrupts();
  nf = 0; prec = (PIND >> 2) & 1; base = maintenant();
  for (int r = 0; r < rep; r++) {
    uint32_t t = maintenant();
    for (int i = 0; i < nd; i++) {
      porteuse(!(i & 1));
      uint32_t fin = t + (uint32_t)d[i] * 2;
      while ((int32_t)(maintenant() - fin) < 0) echantillon(etendu);
      t = fin;
    }
    porteuse(false);
    attendreEcoute(pause);
  }
  interrupts();
  Serial.print("TX "); Serial.println(nd);
  Serial.print("RX "); Serial.print(nf); Serial.println(" :");
  Serial.println("FIN");
}

void traiter(char *l) {
  if (l[0] == 'R') { traiterBrut(l); return; }
  if (l[0] == 'F') { reglerFrequence(l); return; }
  if (l[0] == 'Q') {
    noInterrupts(); nf = 0; prec = (PIND >> 2) & 1; base = maintenant();
    attendreEcoute(200); interrupts();
    Serial.print("Q niveau_initial="); Serial.print(prec); Serial.print(" fronts="); Serial.println(nf);
    Serial.println("FIN"); return;
  }
  char *tok = strtok(l, " ");
  if (!tok || tok[0] != 'S') { Serial.println("ERR"); return; }
  unsigned long baud = atol(strtok(NULL, " "));
  char parite = strtok(NULL, " ")[0];
  uint8_t nbits = atoi(strtok(NULL, " "));
  uint8_t stop = atoi(strtok(NULL, " "));
  uint8_t pol = atoi(strtok(NULL, " "));
  uint32_t ecart = atol(strtok(NULL, " "));
  uint32_t ecoute = atol(strtok(NULL, " "));
  uint32_t pas = 2000000UL / baud;          // ticks de 0,5 µs par bit

  uint8_t octets[64]; int no = 0;
  while ((tok = strtok(NULL, " ")) != NULL && no < 64) octets[no++] = strtol(tok, NULL, 16);

  noInterrupts();                            // tout l'échange est chronométré par Timer1
  nf = 0; prec = (PIND >> 2) & 1; base = maintenant();
  for (int k = 0; k < no; k++) {
    uint8_t bits[13]; int nb = 0, uns = 0;
    bits[nb++] = 0;
    for (uint8_t i = 0; i < nbits; i++) { uint8_t v = (octets[k] >> i) & 1; uns += v; bits[nb++] = v; }
    if (parite == 'E') bits[nb++] = uns & 1;
    else if (parite == 'O') bits[nb++] = !(uns & 1);
    for (uint8_t i = 0; i < stop; i++) bits[nb++] = 1;
    emettreBits(bits, nb, pas, pol);
    attendreEcoute(ecart);
  }
  attendreEcoute(ecoute);
  interrupts();

  Serial.print("TX "); Serial.println(no);
  Serial.print("RX "); Serial.print(nf); Serial.print(" :");
  for (int i = 0; i < nf; i++) { Serial.print(' '); Serial.print(fT[i]); Serial.print(':'); Serial.print(fV[i]); }
  Serial.println();
  Serial.println("FIN");
}

void setup() {
  pinMode(EN_PIN, OUTPUT);
  porteuse(false);
  pinMode(OUT_PIN, INPUT_PULLUP);
  TCCR1A = 0; TCCR1B = _BV(CS11);            // Timer1 libre, prédiviseur 8 -> 0,5 µs
  Serial.begin(115200);
  Serial.println("PRET");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (n) { ligne[n] = 0; n = 0; traiter(ligne); }
    } else if (n < sizeof(ligne) - 1) ligne[n++] = c;
  }
}
