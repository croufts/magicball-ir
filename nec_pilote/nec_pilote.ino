// Émetteur NEC piloté par le PC (port série 115200 bauds).
// Ligne reçue : "A0 A1 CC" en hexadécimal (2 octets d'adresse tels qu'émis, commande),
// optionnellement suivie d'un nombre de répétitions : "00 FF 45 3".
// Réponse : "OK A0 A1 CC".
// Module IR capteur d'obstacle : porteuse 38 kHz générée par le module, EN (D3) actif à l'état HAUT.

const int EN_PIN = 3;

void mark(unsigned int us)  { digitalWrite(EN_PIN, HIGH); delayMicroseconds(us); }
void space(unsigned int us) { digitalWrite(EN_PIN, LOW);  delayMicroseconds(us); }

void envoyerOctet(uint8_t b) {
  for (uint8_t i = 0; i < 8; i++) { mark(560); space((b & 1) ? 1690 : 560); b >>= 1; }
}

void envoyerNEC(uint8_t a0, uint8_t a1, uint8_t c) {
  noInterrupts();
  mark(9000); space(4500);
  envoyerOctet(a0); envoyerOctet(a1); envoyerOctet(c); envoyerOctet(~c);
  mark(560); space(0);
  interrupts();
}

void envoyerRepetition() {               // trame de répétition NEC (touche maintenue)
  noInterrupts();
  mark(9000); space(2250); mark(560); space(0);
  interrupts();
}

char ligne[32];
uint8_t n = 0;

void setup() {
  pinMode(EN_PIN, OUTPUT);
  digitalWrite(EN_PIN, LOW);
  Serial.begin(115200);
  Serial.println("PRET");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (n == 0) continue;
      ligne[n] = 0; n = 0;
      unsigned int a0, a1, cmd, rep = 0;
      int k = sscanf(ligne, "%x %x %x %u", &a0, &a1, &cmd, &rep);
      if (k < 3) { Serial.println("ERR"); continue; }
      envoyerNEC(a0, a1, cmd);
      for (unsigned int i = 0; i < rep; i++) { delay(40); envoyerRepetition(); }
      Serial.print("OK "); Serial.print(a0, HEX); Serial.print(' ');
      Serial.print(a1, HEX); Serial.print(' '); Serial.println(cmd, HEX);
    } else if (n < sizeof(ligne) - 1) {
      ligne[n++] = c;
    }
  }
}
