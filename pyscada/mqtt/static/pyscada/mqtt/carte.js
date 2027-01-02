// Carte des capteurs du réseau maillé (Leaflet + OpenStreetMap)

// centre de la carte (latitude, longitude) et niveau de zoom
var carte = L.map('carte').setView([43.477675, -1.508686], 18);

// fond de carte OpenStreetMap (la mention © est obligatoire)
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '© OpenStreetMap',
  referrerPolicy: 'strict-origin-when-cross-origin'
}).addTo(carte);

// évite une carte grise si le panneau n'est pas encore affiché
setTimeout(function () { carte.invalidateSize(); }, 500);

// dernière mesure reçue par PyScada pour une variable : {heure, valeur}
function derniereMesure(id) {
  if (typeof DATA === "undefined") { return null; } // PyScada pas encore chargé
  var valeurs = DATA[id];
  if (!valeurs || valeurs.length === 0) { return null; }
  var m = valeurs[valeurs.length - 1];
  return { heure: m[0], valeur: m[1] };
}

// les capteurs : position fictive + ID des variables PyScada
// actif = variable envoyée par la passerelle (1 = actif, 0 = inactif)
var capteurs = [
  { nom: "Capteur Orange", lat: 43.47790, lon: -1.50855, couleur: "orange",
    actif: 11, variables: { batterie: 6 } },
  { nom: "Capteur Jaune",  lat: 43.47765, lon: -1.50845, couleur: "yellow",
    actif: 12, variables: { batterie: 1, temperature: 7, luminosite: 8 } },
  { nom: "Capteur Bleu",   lat: 43.47740, lon: -1.50835, couleur: "blue",
    actif: 13, variables: { temperature: 9, luminosite: 10 } }
];

// un rond par capteur : l'intérieur = sa couleur, le contour = son état (gris au départ)
capteurs.forEach(function (c) {
  c.marqueur = L.circleMarker([c.lat, c.lon], {
    fillColor: c.couleur, fillOpacity: 0.9, color: "grey", weight: 4, radius: 10
  }).addTo(carte).bindPopup(c.nom);
});

// actif si la dernière valeur de sa variable "actif" vaut 1
function estActif(c) {
  var m = derniereMesure(c.actif);
  return m !== null && m.valeur == 1;
}

// toutes les 5 secondes : contour vert si actif, rouge sinon
function mettreAJour() {
  capteurs.forEach(function (c) {
    c.marqueur.setStyle({ color: estActif(c) ? "green" : "red" });
  });
}
setInterval(mettreAJour, 5000);
mettreAJour();