// Robot simulé : il joue le rôle du logiciel qui pilote les déplacements.
//
// - Il reçoit des ordres en TCP (port 5050), un ordre par ligne :
//     HOME          -> retour à la position (0, 0)
//     MOVE x y      -> déplacement vers (x, y) en mm
//     STATUS        -> renvoie l'état et la position
//     QUIT          -> ferme la connexion
//   Il répond toujours par une ligne : "OK ...", "STATUS ..." ou "ERR ...".
//
// - Il envoie son état en UDP (port 5051) toutes les 200 ms :
//     "ETAT PRET 12.0 30.0"  ou  "ETAT EN_MOUVEMENT 12.0 30.0"
//
// Option : --panne 0.05 -> 5 % des déplacements échouent ("ERR moteur"),
// pour tester la gestion des erreurs côté acquisition.
//
// Compilation : c++ -std=c++17 -O2 -pthread robot/robot_sim.cpp -o robot/robot_sim

#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <thread>

const int PORT_TCP = 5050;
const int PORT_UDP = 5051;

// Limites de la zone de déplacement (en mm)
const double X_MAX = 200.0;
const double Y_MAX = 100.0;
const double VITESSE = 400.0;  // mm par seconde

// État du robot, partagé entre le fil TCP et le fil UDP
std::mutex verrou;
double position_x = 0.0;
double position_y = 0.0;
std::string etat = "PRET";
std::atomic<bool> en_marche(true);

double probabilite_panne = 0.0;
std::mt19937 generateur(42);

std::string format_position() {
    char texte[64];
    std::snprintf(texte, sizeof(texte), "%.1f %.1f", position_x, position_y);
    return texte;
}

// Envoie l'état du robot en UDP toutes les 200 ms
void envoyer_etat_udp() {
    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    sockaddr_in destination{};
    destination.sin_family = AF_INET;
    destination.sin_port = htons(PORT_UDP);
    inet_pton(AF_INET, "127.0.0.1", &destination.sin_addr);

    while (en_marche) {
        std::string message;
        {
            std::lock_guard<std::mutex> garde(verrou);
            message = "ETAT " + etat + " " + format_position();
        }
        sendto(sock, message.c_str(), message.size(), 0,
               (sockaddr*)&destination, sizeof(destination));
        std::this_thread::sleep_for(std::chrono::milliseconds(200));
    }
    close(sock);
}

// Simule un déplacement : le robot met du temps à aller d'un point à l'autre
std::string deplacer(double x, double y) {
    if (x < 0 || x > X_MAX || y < 0 || y > Y_MAX) {
        return "ERR hors_limites";
    }

    std::uniform_real_distribution<double> tirage(0.0, 1.0);
    if (tirage(generateur) < probabilite_panne) {
        return "ERR moteur";
    }

    double distance;
    {
        std::lock_guard<std::mutex> garde(verrou);
        distance = std::hypot(x - position_x, y - position_y);
        etat = "EN_MOUVEMENT";
    }

    int duree_ms = (int)(distance / VITESSE * 1000);
    std::this_thread::sleep_for(std::chrono::milliseconds(duree_ms));

    std::lock_guard<std::mutex> garde(verrou);
    position_x = x;
    position_y = y;
    etat = "PRET";
    return "OK " + format_position();
}

// Lit une commande et renvoie la réponse
std::string traiter_commande(const std::string& ligne) {
    std::istringstream flux(ligne);
    std::string commande;
    flux >> commande;

    if (commande == "HOME") {
        return deplacer(0.0, 0.0);
    }
    if (commande == "MOVE") {
        double x, y;
        if (!(flux >> x >> y)) {
            return "ERR arguments";
        }
        return deplacer(x, y);
    }
    if (commande == "STATUS") {
        std::lock_guard<std::mutex> garde(verrou);
        return "STATUS " + etat + " " + format_position();
    }
    return "ERR commande_inconnue";
}

// Gère un client TCP jusqu'à ce qu'il se déconnecte
void servir_client(int client) {
    std::string tampon;
    char morceau[256];

    while (true) {
        ssize_t lus = recv(client, morceau, sizeof(morceau), 0);
        if (lus <= 0) {
            break;  // le client s'est déconnecté
        }
        tampon.append(morceau, lus);

        // On traite chaque ligne complète reçue
        size_t fin;
        while ((fin = tampon.find('\n')) != std::string::npos) {
            std::string ligne = tampon.substr(0, fin);
            tampon.erase(0, fin + 1);
            if (!ligne.empty() && ligne.back() == '\r') {
                ligne.pop_back();
            }
            if (ligne == "QUIT") {
                close(client);
                return;
            }
            std::string reponse = traiter_commande(ligne) + "\n";
            std::cout << "  <- " << ligne << "   -> " << reponse << std::flush;
            send(client, reponse.c_str(), reponse.size(), 0);
        }
    }
    close(client);
}

int main(int argc, char* argv[]) {
    for (int i = 1; i < argc - 1; i++) {
        if (std::strcmp(argv[i], "--panne") == 0) {
            probabilite_panne = std::atof(argv[i + 1]);
        }
    }

    int serveur = socket(AF_INET, SOCK_STREAM, 0);
    int oui = 1;
    setsockopt(serveur, SOL_SOCKET, SO_REUSEADDR, &oui, sizeof(oui));

    sockaddr_in adresse{};
    adresse.sin_family = AF_INET;
    adresse.sin_port = htons(PORT_TCP);
    adresse.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    if (bind(serveur, (sockaddr*)&adresse, sizeof(adresse)) < 0) {
        std::perror("bind");
        return 1;
    }
    listen(serveur, 1);

    std::thread fil_udp(envoyer_etat_udp);

    std::cout << "Robot simulé prêt : ordres TCP sur le port " << PORT_TCP
              << ", état UDP sur le port " << PORT_UDP
              << " (panne : " << probabilite_panne * 100 << " %)" << std::endl;

    // Un client à la fois, comme un vrai robot piloté par un seul ordinateur
    while (true) {
        int client = accept(serveur, nullptr, nullptr);
        if (client < 0) {
            break;
        }
        std::cout << "Client connecté" << std::endl;
        servir_client(client);
        std::cout << "Client déconnecté" << std::endl;
    }

    en_marche = false;
    fil_udp.join();
    close(serveur);
    return 0;
}
