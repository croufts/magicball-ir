// Émetteur série (UART) porté par infrarouge 38 kHz, piloté par le PC — MagicBall Lumino.
// Module IR « capteur d'obstacle » : EN (D3) actif à l'état HAUT allume la porteuse 38 kHz du module.
// OUT (D2) = récepteur 38 kHz du module (actif à l'état BAS quand il reçoit) : sert à capter un écho éventuel.
//
// Commande PC (115200 bauds), une ligne :
//   S <baud> <parité N|E|O> <bits 7|8> <stop 1|2> <pol 0|1> <écart_ms> <écoute_ms> <octets hex...>
//   pol 0 : porteuse allumée pendant les bits à 0 (convention IR habituelle, récepteur actif bas)
//   pol 1 : porteuse allumée pendant les bits à 1
//   écart_ms : pause entre octets, pendant laquelle D2 est écouté ; écoute_ms : écoute après le dernier octet.
// Réponse : "TX n" puis "RX k : t1 t2 ..." (instants des fronts sur D2, en µs, depuis la fin du 1er octet)
//   puis "FIN".

const int EN_PIN = 3;
const int OUT_PIN = 2;
const int MAXF = 200;
uint32_t fronts[MAXF];
int nf = 0;
uint32_t t0;

inline void porteuse(bool on) { digitalWrite(EN_PIN, on ? HIGH : LOW); }

void envoyerOctet(uint8_t b, unsigned long baud, char parite, uint8_t bits, uint8_t stop, uint8_t pol) {
  unsigned int T = 1000000UL / baud;
  // bit à 0 -> porteuse si pol 0
  #define BIT(v) porteuse(pol ? (v) : !(v)); delayMicroseconds(T)
  uint8_t uns = 0;
  noInterrupts();
  BIT(0);                                  // start
  for (uint8_t i = 0; i < bits; i++) { uint8_t v = (b >> i) & 1; uns += v; BIT(v); }
  if (parite == 'E') { BIT(uns & 1); }
  else if (parite == 'O') { BIT(!(uns & 1)); }
  for (uint8_t i = 0; i < stop; i++) { BIT(1); }
  porteuse(false);
  interrupts();
}

void ecouter(unsigned long ms) {
  unsigned long fin = millis() + ms;
  int prec = digitalRead(OUT_PIN);
  while ((long)(millis() - fin) < 0) {
    int v = digitalRead(OUT_PIN);
    if (v != prec) {
      prec = v;
      if (nf < MAXF) fronts[nf++] = micros() - t0;
    }
  }
}

char ligne[200];
uint8_t n = 0;

void traiter(char *l) {
  char *tok = strtok(l, " ");
  if (!tok || tok[0] != 'S') { Serial.println("ERR"); return; }
  unsigned long baud = atol(strtok(NULL, " "));
  char parite = strtok(NULL, " ")[0];
  uint8_t bits = atoi(strtok(NULL, " "));
  uint8_t stop = atoi(strtok(NULL, " "));
  uint8_t pol = atoi(strtok(NULL, " "));
  unsigned long ecart = atol(strtok(NULL, " "));
  unsigned long ecoute = atol(strtok(NULL, " "));
  nf = 0;
  int nb = 0;
  t0 = micros();
  while ((tok = strtok(NULL, " ")) != NULL) {
    uint8_t b = strtol(tok, NULL, 16);
    envoyerOctet(b, baud, parite, bits, stop, pol);
    if (nb == 0) t0 = micros();
    nb++;
    delayMicroseconds(300);                // laisse retomber le récepteur après notre propre émission
    ecouter(ecart);
  }
  ecouter(ecoute);
  Serial.print("TX "); Serial.println(nb);
  Serial.print("RX "); Serial.print(nf); Serial.print(" :");
  for (int i = 0; i < nf; i++) { Serial.print(' '); Serial.print(fronts[i]); }
  Serial.println();
  Serial.println("FIN");
}

void setup() {
  pinMode(EN_PIN, OUTPUT);
  porteuse(false);
  pinMode(OUT_PIN, INPUT_PULLUP);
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
