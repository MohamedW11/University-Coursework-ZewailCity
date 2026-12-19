#include <iostream>
#include <string>
#include <fstream>
using namespace std;

template <typename T>
struct Node {
    T data;
    Node<T>* next;
};

enum TicketType {
    normal_request,
    specialist_request,
    urgent_request
};

enum TicketStatus {
    waiting,
    inprogress,
    complete,
    cancled
};

class Ticket {
private:
    int request_id;
    int request_time;
    int location_id;
    int problem_code;
    int priority;
    int assignment_time;
    int start_time;
    int finish_time;
    int technican_id;
    TicketType type;
    TicketStatus status;

public:
    Ticket() {
        request_id = -1;
        request_time = -1;
        location_id = -1;
        problem_code = -1;
        priority = 0;

        assignment_time = -1;
        start_time = -1;
        finish_time = -1;
        technican_id = -1;
        type = normal_request;
        status = waiting;
    }

    Ticket(int rid, int qt, int lid, int pc, TicketType t, int pr = 0) {
        request_id = rid;
        request_time = qt;
        location_id = lid;
        problem_code = pc;
        priority = pr;
        type = t;

        assignment_time = -1;
        start_time = -1;
        finish_time = -1;
        technican_id = -1;

        status = waiting;
    }

    void setAssignmentTime(int at) {
        assignment_time = at;
    }

    void setStartTime(int st) {
        start_time = st;
    }

    void setFinishTime(int ft) {
        finish_time = ft;
    }

    void setTechnicianID(int tid) {
        technican_id = tid;
    }

    void setStatus(TicketStatus s) {
        status = s;
    }

    int getRequestID() const {
        return request_id;
    }

    int getRequestTime() const {
        return request_time;
    }

    int getLocationID() const {
        return location_id;
    }

    int getProblemCode() const {
        return problem_code;
    }

    int getPriority() const {
        return priority;
    }

    int getAssignmentTime() const {
        return assignment_time;
    }

    int getStartTime() const {
        return start_time;
    }

    int getFinishTime() const {
        return finish_time;
    }

    int getTechnicianID() const {
        return technican_id;
    }

    TicketType getType() const {
        return type;
    }

    TicketStatus getStatus() const {
        return status;
    }

    // phase 2
    const char* getTypeLabel() const {
        if (type == normal_request) return "NR";
        if (type == specialist_request) return "SR";
        return "UR";
    }

    // phase 2
    friend ostream& operator<<(ostream& out, const Ticket& t) {
        out << t.request_id;
        return out;
    }
};

enum TechnicianType {
    general_technician,
    specialist_technician
};

class Technician {
private:
    int technician_id;
    TechnicianType type;
    bool available;
    Ticket* current_ticket;
    int busy_time;

public:
    Technician() {
        technician_id = -1;
        type = general_technician;
        available = true;
        current_ticket = nullptr;
        busy_time = 0;
    }

    Technician(int id, TechnicianType t) {
        technician_id = id;
        type = t;
        available = true;
        current_ticket = nullptr;
        busy_time = 0;
    }

    void releaseTicket() {
        current_ticket = nullptr;
        available = true;
    }

    void setAvailable(bool value) {
        available = value;
    }

    void assignTicket(Ticket* t, int at) {
        if (t == nullptr || !available) {
            return;
        }

        current_ticket = t;
        available = false;

        t->setTechnicianID(technician_id);
        t->setAssignmentTime(at);
        t->setStartTime(at);
        t->setStatus(inprogress);
    }

    // phase 2
    void completeTicket(int ft) {
        if (current_ticket == nullptr) {
            return;
        }

        int durationWorked = ft - current_ticket->getStartTime();
        if (durationWorked > 0) {
            busyTime(durationWorked);
        }

        current_ticket->setStatus(complete);
        releaseTicket();
    }

    // phase 2
    void cancelTicket(int ct) {
        if (current_ticket == nullptr) {
            return;
        }

        int durationWorked = ct - current_ticket->getStartTime();
        if (durationWorked > 0) {
            busyTime(durationWorked);
        }

        current_ticket->setStatus(cancled);
        releaseTicket();
    }

    void busyTime(int bt) {
        busy_time = bt + busy_time;
    }

    int getTechnicianID() const {
        return technician_id;
    }

    TechnicianType getType() const {
        return type;
    }

    // phase 2
    const char* getTypeLabel() const {
        if (type == specialist_technician) return "ST";
        return "GT";
    }

    bool isAvailable() const {
        return available;
    }

    Ticket* getCurrentTicket() const {
        return current_ticket;
    }

    int getBusyTime() const {
        return busy_time;
    }

    // phase 2
    friend ostream& operator<<(ostream& out, const Technician& tech) {
        out << tech.technician_id;
        return out;
    }
};

class location {
private:
    int location_id;
    string location_name;
    int ticket_count;

public:
    location() {
        location_id = -1;
        location_name = "";
        ticket_count = 0;
    }

    location(int ld, string ln) {
        location_id = ld;
        location_name = ln;
        ticket_count = 0;
    }

    void setLocationID(int ld) {
        location_id = ld;
    }

    void setLocationName(string ln) {
        location_name = ln;
    }

    void incrementofTicketCount() {
        ticket_count++;
    }

    int getLocationID() const {
        return location_id;
    }

    string getLocationName() const {
        return location_name;
    }

    int getTicketCount() const {
        return ticket_count;
    }
};

class ProblemConfig {
private:
    int problem_code;
    char category;
    int duration;

public:
    ProblemConfig() {
        problem_code = -1;
        category = 'B';
        duration = 0;
    }

    ProblemConfig(int pc, char c, int d) {
        problem_code = pc;
        category = c;
        duration = d;
    }

    int getProblemCode() const {
        return problem_code;
    }

    char getCategory() const {
        return category;
    }

    int getDuration() const {
        return duration;
    }
};

class CancellationEvent {
private:
    int request_id;
    int cancellation_time;

public:
    CancellationEvent() {
        request_id = -1;
        cancellation_time = 0;
    }

    CancellationEvent(int rd, int ct) {
        request_id = rd;
        cancellation_time = ct;
    }

    int getRequestId() const {
        return request_id;
    }

    int getCancellationTime() const {
        return cancellation_time;
    }
};

template <typename T>
class Queue {
private:
    int count;
    Node<T>* front;
    Node<T>* rear;

public:
    Queue() {
        front = nullptr;
        rear = nullptr;
        count = 0;
    }

    bool isempty() const {
        return front == nullptr;
    }

    void eneque(T item) {
        Node<T>* newnode = new Node<T>();
        newnode->data = item;
        newnode->next = nullptr;
        if (isempty()) {
            front = rear = newnode;
        }
        else {
            rear->next = newnode;
            rear = newnode;
        }
        count++;
    }

    T dequeu() {
        if (isempty()) {
            return T{};
        }
        else if (front == rear) {
            T value = front->data;
            delete front;
            front = rear = nullptr;
            count--;
            return value;
        }
        else {
            Node<T>* temp = front;
            front = front->next;
            T value = temp->data;
            delete temp;
            count--;
            return value;
        }
    }

    // phase 2
    T peekFront() const {
        if (isempty()) {
            return T{};
        }
        return front->data;
    }

    // phase 2
    void printPointerIDs() const {
        if (isempty()) {
            cout << "none";
            return;
        }

        Node<T>* curr = front;
        while (curr != nullptr) {
            if (curr->data != nullptr) {
                cout << *(curr->data);
            }
            if (curr->next != nullptr) {
                cout << " ";
            }
            curr = curr->next;
        }
    }

    ~Queue() {
        while (!isempty()) {
            dequeu();
        }
    }

    int getCount() const {
        return count;
    }
};

class UrgentTicketPQ : public Queue<Ticket*> {
public:
    void enqueuePriority(Ticket* item) {
        if (item == nullptr) return;

        int n = getCount();
        bool inserted = false;

        for (int i = 0; i < n; i++) {
            Ticket* current = dequeu();

            bool higher = false;

            if (item->getPriority() > current->getPriority()) {
                higher = true;
            }
            else if (item->getPriority() == current->getPriority()) {
                if (item->getRequestTime() < current->getRequestTime()) {
                    higher = true;
                }
                else if (item->getRequestTime() == current->getRequestTime()) {
                    if (item->getRequestID() < current->getRequestID()) {
                        higher = true;
                    }
                }
            }

            if (!inserted && higher) {
                eneque(item);
                inserted = true;
            }

            eneque(current);
        }

        if (!inserted) {
            eneque(item);
        }
    }
};

class TechnicianPQ : public Queue<Technician*> {
public:
    void enqueuePriority(Technician* item) {
        if (item == nullptr) return;

        int n = getCount();
        bool inserted = false;

        for (int i = 0; i < n; i++) {
            Technician* current = dequeu();

            if (!inserted &&
                item->getTechnicianID() < current->getTechnicianID()) {
                eneque(item);
                inserted = true;
            }

            eneque(current);
        }

        if (!inserted) {
            eneque(item);
        }
    }
};

class NRQueue : public Queue<Ticket*> {
public:
    Ticket* removeByRID(int rid) {
        int n = getCount();
        Ticket* found = nullptr;

        for (int i = 0; i < n; i++) {
            Ticket* t = dequeu();

            if (t->getRequestID() == rid && found == nullptr) {
                found = t;
            }
            else {
                eneque(t);
            }
        }

        return found;
    }
};

class BusyTechQueue : public Queue<Technician*> {
public:
    // phase 2
    void enqueueByTechID(Technician* item) {
        if (item == nullptr) return;

        int n = getCount();
        bool inserted = false;

        for (int i = 0; i < n; i++) {
            Technician* current = dequeu();

            if (!inserted && item->getTechnicianID() < current->getTechnicianID()) {
                eneque(item);
                inserted = true;
            }

            eneque(current);
        }

        if (!inserted) {
            eneque(item);
        }
    }

    Technician* removeByTicketRID(int rid) {
        int n = getCount();
        Technician* found = nullptr;

        for (int i = 0; i < n; i++) {
            Technician* tech = dequeu();
            Ticket* t = tech->getCurrentTicket();

            if (t != nullptr && t->getRequestID() == rid && found == nullptr) {
                found = tech;
            }
            else {
                eneque(tech);
            }
        }

        return found;
    }

    // phase 2
    Technician* removeByNRTicketRID(int rid) {
        int n = getCount();
        Technician* found = nullptr;

        for (int i = 0; i < n; i++) {
            Technician* tech = dequeu();
            Ticket* t = tech->getCurrentTicket();

            if (t != nullptr &&
                t->getType() == normal_request &&
                t->getRequestID() == rid &&
                found == nullptr) {
                found = tech;
            }
            else {
                eneque(tech);
            }
        }

        return found;
    }

    // phase 2
    Technician* popFinishedAt(int minute) {
        int n = getCount();
        Technician* found = nullptr;

        for (int i = 0; i < n; i++) {
            Technician* tech = dequeu();
            Ticket* t = tech->getCurrentTicket();

            if (t != nullptr && t->getFinishTime() == minute && found == nullptr) {
                found = tech;
            }
            else {
                eneque(tech);
            }
        }

        return found;
    }
};

class CompletedTicketQueue : public Queue<Ticket*> {
public:
    void insertByFTAndRID(Ticket* item) {
        if (item == nullptr) return;

        int n = getCount();
        bool inserted = false;

        for (int i = 0; i < n; i++) {
            Ticket* current = dequeu();

            bool before = false;

            if (item->getFinishTime() < current->getFinishTime()) {
                before = true;
            }
            else if (item->getFinishTime() == current->getFinishTime()) {
                if (item->getRequestID() < current->getRequestID()) {
                    before = true;
                }
            }

            if (!inserted && before) {
                eneque(item);
                inserted = true;
            }

            eneque(current);
        }

        if (!inserted) {
            eneque(item);
        }
    }
};

class ProblemConfigQueue : public Queue<ProblemConfig*> {
public:
    ProblemConfig* findByPC(int pc) {
        int n = getCount();
        ProblemConfig* found = nullptr;

        for (int i = 0; i < n; i++) {
            ProblemConfig* current = dequeu();

            if (current->getProblemCode() == pc) {
                found = current;
            }

            eneque(current);
        }

        return found;
    }
};

class ITUnit {
private:
    // phase 2
    void assignOneTicket(Ticket* t, Technician* tech, int currentMinute,
                         ProblemConfigQueue& problemConfigs, BusyTechQueue& busyTechs) {
        if (t == nullptr || tech == nullptr) {
            return;
        }

        ProblemConfig* pc = problemConfigs.findByPC(t->getProblemCode());
        int duration = 1;
        if (pc != nullptr) {
            duration = pc->getDuration();
        }

        tech->assignTicket(t, currentMinute);
        t->setFinishTime(currentMinute + duration);
        busyTechs.enqueueByTechID(tech);
    }

public:
    NRQueue waitingNR;
    Queue<Ticket*> waitingSR;
    UrgentTicketPQ waitingUR;

    TechnicianPQ freeST;
    TechnicianPQ freeGT;

    void addTicket(Ticket* t) {
        if (t == nullptr) return;

        if (t->getType() == normal_request) {
            waitingNR.eneque(t);
        }
        else if (t->getType() == specialist_request) {
            waitingSR.eneque(t);
        }
        else if (t->getType() == urgent_request) {
            waitingUR.enqueuePriority(t);
        }
    }

    void addTechnician(Technician* tech) {
        if (tech == nullptr) return;

        if (tech->getType() == specialist_technician) {
            freeST.enqueuePriority(tech);
        }
        else {
            freeGT.enqueuePriority(tech);
        }
    }

    // phase 2
    bool allWaitingEmpty() const {
        return waitingNR.isempty() && waitingSR.isempty() && waitingUR.isempty();
    }

    // phase 2
    void assignTickets(int currentMinute, ProblemConfigQueue& problemConfigs, BusyTechQueue& busyTechs) {
        while (!waitingUR.isempty() && (!freeGT.isempty() || !freeST.isempty())) {
            Ticket* t = waitingUR.dequeu();
            Technician* tech = nullptr;

            if (!freeGT.isempty()) {
                tech = freeGT.dequeu();
            }
            else {
                tech = freeST.dequeu();
            }

            assignOneTicket(t, tech, currentMinute, problemConfigs, busyTechs);
        }

        while (!waitingSR.isempty() && !freeST.isempty()) {
            Ticket* t = waitingSR.dequeu();
            Technician* tech = freeST.dequeu();

            assignOneTicket(t, tech, currentMinute, problemConfigs, busyTechs);
        }

        while (!waitingNR.isempty() && !freeGT.isempty()) {
            Ticket* t = waitingNR.dequeu();
            Technician* tech = freeGT.dequeu();

            assignOneTicket(t, tech, currentMinute, problemConfigs, busyTechs);
        }
    }
};

// phase 2
class Organizer;

// phase 2
class UI {
public:
    char readMode() {
        string input;
        while (true) {
            cout << "Choose mode [I=Interactive, S=Silent]: ";
            cin >> input;

            if (input == "I" || input == "i" || input == "1") {
                return 'I';
            }
            if (input == "S" || input == "s" || input == "2") {
                return 'S';
            }
            cout << "Invalid choice. Enter I or S.\n";
        }
    }

    string readInputFileName() {
        string name;
        cout << "Input file: ";
        cin >> name;
        return name;
    }

    string readOutputFileName() {
        string name;
        cout << "Output file: ";
        cin >> name;
        return name;
    }

    void printHeader() {
        cout << "University IT Support Management System\n";
    }

    void printSilentStart() {
        cout << "\nSilent Mode\n";
        cout << "Simulation Starts...\n";
    }

    void printSimulationEnd(bool saved) {
        if (saved) {
            cout << "\nSimulation ends, Output file created.\n";
        }
        else {
            cout << "\nSimulation ends, Failed to create output file.\n";
        }
    }

    void displayState(
        int currentMinute,
        UrgentTicketPQ& waitingUR,
        Queue<Ticket*>& waitingSR,
        NRQueue& waitingNR,
        TechnicianPQ& freeST,
        TechnicianPQ& freeGT,
        BusyTechQueue& busyTechs,
        CompletedTicketQueue& finishedTickets,
        Queue<Ticket*>& cancelledTickets,
        location* locations,
        int locationCount,
        ProblemConfigQueue& problemConfigs
    );

    void displayMinute(Organizer& system);
};

class Organizer {
public:
    ITUnit unit;

    // phase 2
    Queue<Ticket*> futureRequests;
    Queue<Ticket*> allTickets;
    TechnicianPQ allTechnicians;

    BusyTechQueue busyTechs;
    CompletedTicketQueue finishedTickets;
    Queue<Ticket*> cancelledTickets;

    Queue<CancellationEvent*> cancellationEvents;
    ProblemConfigQueue problemConfigs;

    location* locations;
    int locationCount;

    int totalTickets;
    // phase 2
    int totalNR;
    int totalSR;
    int totalUR;

    int completedNR;
    int completedSR;
    int completedUR;

    int stCount;
    int gtCount;

    long long totalWaitingTime;
    long long totalResolutionTime;

    int currentMinute;

    Organizer() {
        locations = nullptr;
        locationCount = 0;

        totalTickets = 0;
        // phase 2
        totalNR = 0;
        totalSR = 0;
        totalUR = 0;

        completedNR = 0;
        completedSR = 0;
        completedUR = 0;

        stCount = 0;
        gtCount = 0;

        totalWaitingTime = 0;
        totalResolutionTime = 0;

        currentMinute = 0;
    }

    void initializeLocations(int L) {
        delete[] locations;
        locationCount = L;
        if (L > 0) {
            locations = new location[L];
        }
        else {
            locations = nullptr;
        }
    }

    location* getLocation(int lid) {
        if (lid < 1 || lid > locationCount) {
            return nullptr;
        }
        return &locations[lid - 1];
    }

    // phase 2
    bool isSimulationDone() const {
        return futureRequests.isempty() &&
               cancellationEvents.isempty() &&
               unit.allWaitingEmpty() &&
               busyTechs.isempty();
    }

    // phase 2
    void completeDueServices() {
        Technician* tech = busyTechs.popFinishedAt(currentMinute);
        while (tech != nullptr) {
            Ticket* t = tech->getCurrentTicket();

            tech->completeTicket(currentMinute);
            unit.addTechnician(tech);

            if (t != nullptr) {
                finishedTickets.insertByFTAndRID(t);

                if (t->getType() == normal_request) {
                    completedNR++;
                }
                else if (t->getType() == specialist_request) {
                    completedSR++;
                }
                else {
                    completedUR++;
                }

                totalWaitingTime += (t->getStartTime() - t->getRequestTime());
                totalResolutionTime += (t->getFinishTime() - t->getRequestTime());
            }

            tech = busyTechs.popFinishedAt(currentMinute);
        }
    }

    // phase 2
    void insertArrivals() {
        while (!futureRequests.isempty()) {
            Ticket* nextTicket = futureRequests.peekFront();
            if (nextTicket->getRequestTime() <= currentMinute) {
                futureRequests.dequeu();
                unit.addTicket(nextTicket);
            }
            else {
                break;
            }
        }
    }

    // phase 2
    void processCancellations() {
        while (!cancellationEvents.isempty()) {
            CancellationEvent* ev = cancellationEvents.peekFront();
            if (ev->getCancellationTime() <= currentMinute) {
                cancellationEvents.dequeu();
                int rid = ev->getRequestId();

                Ticket* waitingTicket = unit.waitingNR.removeByRID(rid);
                if (waitingTicket != nullptr) {
                    waitingTicket->setStatus(cancled);
                    cancelledTickets.eneque(waitingTicket);
                }
                else {
                    Technician* busyTech = busyTechs.removeByNRTicketRID(rid);
                    if (busyTech != nullptr) {
                        Ticket* activeTicket = busyTech->getCurrentTicket();
                        busyTech->cancelTicket(currentMinute);
                        unit.addTechnician(busyTech);

                        if (activeTicket != nullptr) {
                            cancelledTickets.eneque(activeTicket);
                        }
                    }
                }

                delete ev;
            }
            else {
                break;
            }
        }
    }

    bool loadFile(const char* filename);
    // phase 2
    void runSimulator(bool interactive, UI& ui);
    // phase 2
    bool saveOutputFile(const char* filename);

    ~Organizer() {
        delete[] locations;

        // phase 2
        while (!allTickets.isempty()) {
            Ticket* t = allTickets.dequeu();
            delete t;
        }

        while (!allTechnicians.isempty()) {
            Technician* tech = allTechnicians.dequeu();
            delete tech;
        }

        while (!problemConfigs.isempty()) {
            ProblemConfig* pc = problemConfigs.dequeu();
            delete pc;
        }

        while (!cancellationEvents.isempty()) {
            CancellationEvent* ev = cancellationEvents.dequeu();
            delete ev;
        }
    }
};

bool Organizer::loadFile(const char* filename) {
    ifstream file(filename);

    if (!file.is_open()) {
        cout << "Error opening file!" << endl;
        return false;
    }

    int L = 0;
    if (!(file >> L)) {
        cout << "Error reading location count!" << endl;
        return false;
    }

    initializeLocations(L);

    for (int i = 0; i < L; i++) {
        string name;
        file >> name;

        locations[i].setLocationID(i + 1);
        locations[i].setLocationName(name);
    }

    int K = 0;
    file >> K;

    for (int i = 1; i <= K; i++) {
        char category;
        int duration;

        file >> category >> duration;

        ProblemConfig* p = new ProblemConfig(i, category, duration);
        problemConfigs.eneque(p);
    }

    file >> stCount >> gtCount;

    for (int i = 1; i <= stCount; i++) {
        Technician* tech = new Technician(i, specialist_technician);
        unit.addTechnician(tech);
        // phase 2
        allTechnicians.enqueuePriority(tech);
    }

    for (int i = 1; i <= gtCount; i++) {
        Technician* tech = new Technician(stCount + i, general_technician);
        unit.addTechnician(tech);
        // phase 2
        allTechnicians.enqueuePriority(tech);
    }

    int R = 0;
    file >> R;

    totalTickets = R;

    for (int i = 0; i < R; i++) {
        string type;
        int qt, rid, lid, pc;
        int pr = 0;

        file >> type >> qt >> rid >> lid >> pc;

        TicketType ticketType;

        if (type == "NR") {
            ticketType = normal_request;
            // phase 2
            totalNR++;
        }
        else if (type == "SR") {
            ticketType = specialist_request;
            // phase 2
            totalSR++;
        }
        else if (type == "UR") {
            ticketType = urgent_request;
            file >> pr;
            // phase 2
            totalUR++;
        }
        else {
            cout << "Invalid ticket type!" << endl;
            return false;
        }

        Ticket* t = new Ticket(rid, qt, lid, pc, ticketType, pr);
        // phase 2
        futureRequests.eneque(t);
        allTickets.eneque(t);

        location* loc = getLocation(lid);
        if (loc != nullptr) {
            loc->incrementofTicketCount();
        }
    }

    int C = 0;
    file >> C;

    for (int i = 0; i < C; i++) {
        int ct, rid;
        file >> ct >> rid;

        CancellationEvent* event = new CancellationEvent(rid, ct);
        cancellationEvents.eneque(event);
    }

    file.close();
    return true;
}

// phase 2
void Organizer::runSimulator(bool interactive, UI& ui) {
    currentMinute = 0;

    do {
        currentMinute++;

        completeDueServices();

        insertArrivals();

        processCancellations();

        unit.assignTickets(currentMinute, problemConfigs, busyTechs);

        if (interactive) {
            ui.displayMinute(*this);
            cout << "Press Enter to advance to the next minute.";
            cin.get();
        }
    } while (!isSimulationDone());
}

// phase 2
bool Organizer::saveOutputFile(const char* filename) {
    ofstream outFile(filename);
    if (!outFile.is_open()) {
        return false;
    }

    outFile << "FT RID QT WT ST AT TID LID\n";

    int completedCount = finishedTickets.getCount();
    for (int i = 0; i < completedCount; i++) {
        Ticket* t = finishedTickets.dequeu();

        int wt = t->getStartTime() - t->getRequestTime();
        outFile << t->getFinishTime() << " "
                << t->getRequestID() << " "
                << t->getRequestTime() << " "
                << wt << " "
                << t->getStartTime() << " "
                << t->getAssignmentTime() << " "
                << t->getTechnicianID() << " "
                << t->getLocationID() << "\n";

        finishedTickets.eneque(t);
    }

    int cancelledCount = cancelledTickets.getCount();
    int totalTechs = stCount + gtCount;

    long long totalBusy = 0;
    int techListCount = allTechnicians.getCount();
    for (int i = 0; i < techListCount; i++) {
        Technician* tech = allTechnicians.dequeu();
        totalBusy += tech->getBusyTime();
        allTechnicians.eneque(tech);
    }

    double avgWT = 0.0;
    double avgRT = 0.0;
    if (completedCount > 0) {
        avgWT = (double)totalWaitingTime / completedCount;
        avgRT = (double)totalResolutionTime / completedCount;
    }

    double avgBusy = 0.0;
    double avgUtil = 0.0;
    if (totalTechs > 0) {
        avgBusy = (double)totalBusy / totalTechs;
        if (currentMinute > 0) {
            avgUtil = (100.0 * totalBusy) / (totalTechs * currentMinute);
        }
    }

    outFile << "Requests: " << totalTickets
            << " [NR: " << totalNR << ", SR: " << totalSR << ", UR: " << totalUR << "]\n";
    outFile << "Completed: " << completedCount
            << " [NR: " << completedNR << ", SR: " << completedSR << ", UR: " << completedUR << "]\n";
    outFile << "Cancelled: " << cancelledCount << "\n";
    outFile << "Locations: " << locationCount << "\n";
    outFile << "Technicians: " << totalTechs
            << " [Specialist: " << stCount << ", General: " << gtCount << "]\n";

    outFile << fixed;
    outFile.precision(2);
    outFile << "Average waiting time: " << avgWT << "\n";
    outFile << "Average resolution time: " << avgRT << "\n";
    outFile << "Average busy time: " << avgBusy << "\n";
    outFile << "Simulation time: " << currentMinute << "\n";
    outFile << "Average utilisation: " << avgUtil << "%\n";

    outFile << "Individual busy times: ";
    if (techListCount == 0) {
        outFile << "none. ";
    }
    else {
        for (int i = 0; i < techListCount; i++) {
            Technician* tech = allTechnicians.dequeu();
            outFile << "technician " << tech->getTechnicianID()
                    << " = " << tech->getBusyTime();
            if (i < techListCount - 1) {
                outFile << "; ";
            }
            else {
                outFile << ". ";
            }
            allTechnicians.eneque(tech);
        }
    }
    outFile << "Total = " << totalBusy << " minutes.\n";

    outFile << "Location ticket counts: ";
    if (locationCount == 0) {
        outFile << "none.\n";
    }
    else {
        for (int i = 0; i < locationCount; i++) {
            outFile << locations[i].getLocationName()
                    << " = " << locations[i].getTicketCount();
            if (i < locationCount - 1) {
                outFile << "; ";
            }
            else {
                outFile << ".\n";
            }
        }
    }

    outFile.close();
    return true;
}

// phase 2
void UI::displayState(
    int currentMinute,
    UrgentTicketPQ& waitingUR,
    Queue<Ticket*>& waitingSR,
    NRQueue& waitingNR,
    TechnicianPQ& freeST,
    TechnicianPQ& freeGT,
    BusyTechQueue& busyTechs,
    CompletedTicketQueue& finishedTickets,
    Queue<Ticket*>& cancelledTickets,
    location* locations,
    int locationCount,
    ProblemConfigQueue& problemConfigs
) {
    cout << "\nUniversity IT Support Management System\n";
    cout << "Minute: " << currentMinute << "\n";

    cout << "Waiting UR (priority, QT, RID): ";
    waitingUR.printPointerIDs();
    cout << "\n";

    cout << "Waiting SR (FCFS): ";
    waitingSR.printPointerIDs();
    cout << "\n";

    cout << "Waiting NR (FCFS): ";
    waitingNR.printPointerIDs();
    cout << "\n";

    cout << "Available technicians: ST=" << freeST.getCount()
         << " GT=" << freeGT.getCount() << "\n";

    cout << "Working technicians:\n";
    int busyCount = busyTechs.getCount();
    if (busyCount == 0) {
        cout << "  none\n";
    }
    else {
        for (int i = 0; i < busyCount; i++) {
            Technician* tech = busyTechs.dequeu();
            Ticket* t = tech->getCurrentTicket();

            if (t != nullptr) {
                string locName = "UNKNOWN";
                int lid = t->getLocationID();
                if (lid >= 1 && lid <= locationCount && locations != nullptr) {
                    locName = locations[lid - 1].getLocationName();
                }

                ProblemConfig* pc = problemConfigs.findByPC(t->getProblemCode());
                char cat = (pc != nullptr) ? pc->getCategory() : '?';

                cout << "  " << tech->getTypeLabel() << " " << *tech
                     << " -> " << t->getTypeLabel() << " " << *t
                     << " | " << locName
                     << " | PC " << t->getProblemCode() << " (" << cat << ")"
                     << " | ST " << t->getStartTime()
                     << " | FT " << t->getFinishTime() << "\n";
            }

            busyTechs.eneque(tech);
        }
    }

    cout << "Completed (FT, RID order): ";
    finishedTickets.printPointerIDs();
    cout << "\n";

    cout << "Accepted cancellations: " << cancelledTickets.getCount() << " [";
    if (!cancelledTickets.isempty()) {
        cancelledTickets.printPointerIDs();
    }
    cout << "]\n";
}

void UI::displayMinute(Organizer& sys) {
    displayState(
        sys.currentMinute,
        sys.unit.waitingUR,
        sys.unit.waitingSR,
        sys.unit.waitingNR,
        sys.unit.freeST,
        sys.unit.freeGT,
        sys.busyTechs,
        sys.finishedTickets,
        sys.cancelledTickets,
        sys.locations,
        sys.locationCount,
        sys.problemConfigs
    );
}

// phase 2
int main() {
    UI ui;
    ui.printHeader();

    char mode = ui.readMode();
    string inputFilename = ui.readInputFileName();
    string outputFilename = ui.readOutputFileName();

    Organizer system;
    if (!system.loadFile(inputFilename.c_str())) {
        return 0;
    }

    cin.ignore(10000, '\n');

    bool interactive = (mode == 'I');
    if (!interactive) {
        ui.printSilentStart();
    }

    system.runSimulator(interactive, ui);

    bool saved = system.saveOutputFile(outputFilename.c_str());
    ui.printSimulationEnd(saved);

    return 0;
}
