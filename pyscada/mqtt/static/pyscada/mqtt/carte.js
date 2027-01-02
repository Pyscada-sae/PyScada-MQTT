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

// la liste des capteurs du réseau (positions fictives pour l'instant)
var capteurs = [
  { nom: "Capteur Orange", lat: 43.47790, lon: -1.50855, couleur: "orange" },
  { nom: "Capteur Jaune",  lat: 43.47765, lon: -1.50845, couleur: "yellow" },
  { nom: "Capteur Bleu",   lat: 43.47740, lon: -1.50835, couleur: "blue" }
];

// un rond de couleur par capteur, avec son nom au clic
capteurs.forEach(function (c) {
  L.circleMarker([c.lat, c.lon], { color: c.couleur, radius: 10 })
    .addTo(carte)
    .bindPopup(c.nom + "<br>Lat : " + c.lat + "<br>Lon : " + c.lon);
  });