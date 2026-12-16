// Test du module IR : alterne la broche EN (D3) entre HAUT et BAS toutes les secondes.
// Regarder la LED IR du module à la caméra : elle doit clignoter.
// La LED « L » de l'Uno s'allume quand D3 est HAUT : comparer avec la LED IR
// pour savoir si EN est actif à l'état haut ou bas.

const int EN_PIN = 3;

void setup() {
  pinMode(EN_PIN, OUTPUT);
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
}

void loop() {
  digitalWrite(EN_PIN, HIGH);
  digitalWrite(LED_BUILTIN, HIGH);
  Serial.println("D3 HAUT (LED L allumee)");
  delay(1000);

  digitalWrite(EN_PIN, LOW);
  digitalWrite(LED_BUILTIN, LOW);
  Serial.println("D3 BAS (LED L eteinte)");
  delay(1000);
}
