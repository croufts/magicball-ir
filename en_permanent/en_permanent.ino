// Réglage de la fréquence du module IR : EN (D3) maintenu HAUT, le module émet en continu.
// Tourner les potentiomètres pour que la main soit détectée le plus loin possible.
void setup() {
  pinMode(3, OUTPUT);
  digitalWrite(3, HIGH);
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, HIGH);
}
void loop() {}
