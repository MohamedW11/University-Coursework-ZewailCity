#include <iostream>
#include <string>
#include <fstream>
#include <cstdlib>
#include <ctime>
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
    cancelled,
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
    void busyTime(int bt) {
        busy_time = bt + busy_time;
    }

    int getTechnicianID() const {
        return technician_id;
    }

    TechnicianType getType() const {
        return type;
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
    bool isempty() {
        return front == nullptr;
    }
    void enqueue(T item) {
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
    T dequeue() {
        if (isempty()) {
            cout << "The queue is empty";
            return T{};
        }
        else if (front == rear) {
            T value = front->data;
            delete front;
            front = rear = NULL;
            count--;
            return value;

        }
        else {
            Node<T>* temp;
            temp = front;
            front = front->next;
            T value = temp->data;
            delete temp;
            count--;
            return value;

        }


    }
    // Look at the front item without removing it (returns T{} if empty).
    T peek() {
        if (isempty()) {
            return T{};
        }
        return front->data;
    }
    ~Queue() {
        while (!isempty()) {
            dequeue();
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
            Ticket* current = dequeue();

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
                enqueue(item);
                inserted = true;
            }

            enqueue(current);
        }

        if (!inserted) {
            enqueue(item);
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
            Technician* current = dequeue();

            if (!inserted &&
                item->getTechnicianID() < current->getTechnicianID()) {
                enqueue(item);
                inserted = true;
            }

            enqueue(current);
        }

        if (!inserted) {
            enqueue(item);
        }
    }
};

class NRQueue : public Queue<Ticket*> {
public:
    Ticket* removeByRID(int rid) {
        int n = getCount();
        Ticket* found = nullptr;

        for (int i = 0; i < n; i++) {
            Ticket* t = dequeue();

            if (t->getRequestID() == rid && found == nullptr) {
                found = t;
            }
            else {
                enqueue(t);
            }
        }

        return found;
    }
};

class BusyTechQueue : public Queue<Technician*> {
public:
    Technician* removeByTicketRID(int rid) {
        int n = getCount();
        Technician* found = nullptr;

        for (int i = 0; i < n; i++) {
            Technician* tech = dequeue();
            Ticket* t = tech->getCurrentTicket();

            if (t != nullptr && t->getRequestID() == rid && found == nullptr) {
                found = tech;
            }
            else {
                enqueue(tech);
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
            Ticket* current = dequeue();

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
                enqueue(item);
                inserted = true;
            }

            enqueue(current);
        }

        if (!inserted) {
            enqueue(item);
        }
    }
};


class ProblemConfigQueue : public Queue<ProblemConfig*> {
public:
    ProblemConfig* findByPC(int pc) {
        int n = getCount();
        ProblemConfig* found = nullptr;

        for (int i = 0; i < n; i++) {
            ProblemConfig* current = dequeue();

            if (current->getProblemCode() == pc) {
                found = current;
            }

            enqueue(current);
        }

        return found;
    }
};


class ITUnit {
public:
    NRQueue waitingNR;
    Queue<Ticket*> waitingSR;
    UrgentTicketPQ waitingUR;

    TechnicianPQ freeST;
    TechnicianPQ freeGT;

    void addTicket(Ticket* t) {
        if (t == nullptr) return;

        if (t->getType() == normal_request) {
            waitingNR.enqueue(t);
        }
        else if (t->getType() == specialist_request) {
            waitingSR.enqueue(t);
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
};


class Organizer {
public:
    ITUnit unit;

    // Requests read from the file. A ticket moves from here into a waiting
    // list only when the clock reaches its request time (QT).
    Queue<Ticket*> pendingRequests;

    BusyTechQueue busyTechs;
    CompletedTicketQueue finishedTickets;
    Queue<Ticket*> cancelledTickets;

    Queue<CancellationEvent*> cancellationEvents;
    ProblemConfigQueue problemConfigs;

    location* locations;
    int locationCount;

    int totalTickets;
    int currentMinute;

    Organizer() {
        locations = nullptr;
        locationCount = 0;
        totalTickets = 0;
        currentMinute = 0;
    }

    void initializeLocations(int L) {
        delete[] locations;
        locationCount = L;
        locations = new location[L];
    }

    location* getLocation(int lid) {
        if (lid < 1 || lid > locationCount) {
            return nullptr;
        }
        return &locations[lid - 1];
    }

    bool allTicketsDone() {
        int finished = finishedTickets.getCount();
        int cancelledCount = cancelledTickets.getCount();

        return finished + cancelledCount == totalTickets;
    }

    bool loadFile(const char* filename);
    void runSimulator(bool interactive);

    ~Organizer() {
        delete[] locations;
    }
};






// ---------------------------------------------------------------
// File loading
// ---------------------------------------------------------------

bool Organizer::loadFile(const char* filename) {
    ifstream file(filename);

    if (!file.is_open()) {
        cout << "Error: cannot open file " << filename << endl;
        return false;
    }

    // 1. Locations
    int L;
    if (!(file >> L) || L < 0) {
        cout << "Error: invalid number of locations" << endl;
        return false;
    }
    initializeLocations(L);
    for (int i = 0; i < L; i++) {
        string name;
        if (!(file >> name)) {
            cout << "Error: missing location name" << endl;
            return false;
        }
        locations[i].setLocationID(i + 1);
        locations[i].setLocationName(name);
    }

    // 2. Problem configurations (problem code = row number, starting at 1)
    int K;
    if (!(file >> K) || K < 0) {
        cout << "Error: invalid number of problem codes" << endl;
        return false;
    }
    for (int i = 1; i <= K; i++) {
        char category;
        int duration;
        if (!(file >> category >> duration)) {
            cout << "Error: problem configuration row " << i << " is incomplete" << endl;
            return false;
        }
        if ((category != 'B' && category != 'H') || duration <= 0) {
            cout << "Error: problem configuration row " << i
                 << " must have category B or H and a positive duration" << endl;
            return false;
        }
        problemConfigs.enqueue(new ProblemConfig(i, category, duration));
    }

    // 3. Technicians (all ST first, then all GT)
    int stCount, gtCount;
    if (!(file >> stCount >> gtCount) || stCount < 0 || gtCount < 0) {
        cout << "Error: invalid technician counts" << endl;
        return false;
    }
    for (int i = 1; i <= stCount; i++)
        unit.addTechnician(new Technician(i, specialist_technician));
    for (int i = 1; i <= gtCount; i++)
        unit.addTechnician(new Technician(stCount + i, general_technician));

    // 4. Requests -> go to pendingRequests, NOT to the waiting lists.
    int R;
    if (!(file >> R) || R < 0) {
        cout << "Error: invalid number of requests" << endl;
        return false;
    }
    totalTickets = R;

    int lastQT = 1;
    for (int i = 0; i < R; i++) {
        string type;
        int qt, rid, lid, pc;
        int pr = 0;

        if (!(file >> type >> qt >> rid >> lid >> pc)) {
            cout << "Error: request record " << (i + 1) << " is incomplete" << endl;
            return false;
        }

        TicketType ticketType;
        if (type == "NR")      ticketType = normal_request;
        else if (type == "SR") ticketType = specialist_request;
        else if (type == "UR") ticketType = urgent_request;
        else {
            cout << "Error: invalid ticket type '" << type
                 << "' in request record " << (i + 1) << endl;
            return false;
        }

        if (ticketType == urgent_request) {
            if (!(file >> pr) || pr <= 0) {
                cout << "Error: UR request " << rid << " needs a positive priority" << endl;
                return false;
            }
        }

        if (rid <= 0) {
            cout << "Error: request ID must be positive (request record "
                 << (i + 1) << ")" << endl;
            return false;
        }
        if (qt < lastQT) {
            cout << "Error: request " << rid
                 << " has QT smaller than 1 or is out of order" << endl;
            return false;
        }
        lastQT = qt;

        location* loc = getLocation(lid);
        if (loc == nullptr) {
            cout << "Error: request " << rid << " has an invalid location " << lid << endl;
            return false;
        }

        ProblemConfig* cfg = problemConfigs.findByPC(pc);
        if (cfg == nullptr) {
            cout << "Error: request " << rid << " has an invalid problem code " << pc << endl;
            return false;
        }
        // NR and UR need category B, SR needs category H
        char needed = (ticketType == specialist_request) ? 'H' : 'B';
        if (cfg->getCategory() != needed) {
            cout << "Error: request " << rid << " uses problem code " << pc
                 << " of the wrong category for its type" << endl;
            return false;
        }

        Ticket* t = new Ticket(rid, qt, lid, pc, ticketType, pr);
        pendingRequests.enqueue(t);
        loc->incrementofTicketCount();
    }

    // 5. Cancellation events (unknown IDs are fine here, they are ignored later)
    int C;
    if (!(file >> C) || C < 0) {
        cout << "Error: invalid number of cancellations" << endl;
        return false;
    }
    for (int i = 0; i < C; i++) {
        int ct, rid;
        if (!(file >> ct >> rid)) {
            cout << "Error: cancellation record " << (i + 1) << " is incomplete" << endl;
            return false;
        }
        cancellationEvents.enqueue(new CancellationEvent(rid, ct));
    }

    file.close();
    cout << "File loaded successfully!" << endl;
    return true;
}




// ---------------------------------------------------------------
// PLACEHOLDER simulator (random events). It will be replaced by the real
// minute-by-minute simulation in Phase 2.
// ---------------------------------------------------------------

void Organizer::runSimulator(bool interactive) {
    srand((unsigned)time(nullptr));

    currentMinute = 0;

    while (!allTicketsDone()) {
        currentMinute++;

        // Move requests whose QT has arrived into the waiting lists
        while (!pendingRequests.isempty() &&
               pendingRequests.peek()->getRequestTime() <= currentMinute) {
            unit.addTicket(pendingRequests.dequeue());
        }

        int n = rand() % 100 + 1;

        // UR -> Finished
        if (n >= 10 && n < 20) {
            if (!unit.waitingUR.isempty()) {
                Ticket* t = unit.waitingUR.dequeue();

                t->setStatus(complete);
                t->setFinishTime(currentMinute);

                finishedTickets.insertByFTAndRID(t);
            }
        }

        // SR -> Finished
        else if (n >= 20 && n < 30) {
            if (!unit.waitingSR.isempty()) {
                Ticket* t = unit.waitingSR.dequeue();

                t->setStatus(complete);
                t->setFinishTime(currentMinute);

                finishedTickets.insertByFTAndRID(t);
            }
        }

        // NR -> Finished
        else if (n >= 30 && n < 45) {
            if (!unit.waitingNR.isempty()) {
                Ticket* t = unit.waitingNR.dequeue();

                t->setStatus(complete);
                t->setFinishTime(currentMinute);

                finishedTickets.insertByFTAndRID(t);
            }
        }

        // NR -> Cancelled
        else if (n >= 45 && n < 50) {
            if (!unit.waitingNR.isempty()) {
                Ticket* t = unit.waitingNR.dequeue();

                t->setStatus(cancelled);
                cancelledTickets.enqueue(t);
            }
        }

        // Free ST -> Busy
        else if (n >= 50 && n < 60) {
            if (!unit.freeST.isempty()) {
                Technician* tech = unit.freeST.dequeue();

                tech->setAvailable(false);
                busyTechs.enqueue(tech);
            }
        }

        // Free GT -> Busy
        else if (n >= 60 && n < 70) {
            if (!unit.freeGT.isempty()) {
                Technician* tech = unit.freeGT.dequeue();

                tech->setAvailable(false);
                busyTechs.enqueue(tech);
            }
        }

        // Busy Technician -> Free
        else if (n >= 70 && n < 85) {
            if (!busyTechs.isempty()) {
                Technician* tech = busyTechs.dequeue();

                tech->releaseTicket();
                unit.addTechnician(tech);
            }
        }
    }

    cout << "Simulation Finished!" << endl;
    cout << "Total Tickets: " << totalTickets << endl;
    cout << "Finished: "
        << finishedTickets.getCount() << endl;
    cout << "Cancelled: "
        << cancelledTickets.getCount() << endl;
    cout << "Simulation Minutes: "
        << currentMinute << endl;
}



class UI {
public:
    void printTickets(const char* name, Queue<Ticket*>& q) {
        cout << name << ": ";

        int n = q.getCount();

        if (n == 0) {
            cout << "Empty";
        }

        for (int i = 0; i < n; i++) {
            Ticket* t = q.dequeue();

            cout << t->getRequestID() << " ";

            q.enqueue(t);
        }

        cout << endl;
    }

    void display(Organizer& system) {
        cout << "\n------------------------\n";
        cout << "Minute: " << system.currentMinute << endl;

        printTickets("Waiting NR", system.unit.waitingNR);
        printTickets("Waiting SR", system.unit.waitingSR);
        printTickets("Waiting UR", system.unit.waitingUR);

        printTickets("Finished", system.finishedTickets);
        printTickets("Cancelled", system.cancelledTickets);

        cout << "------------------------\n";
    }
};





int main() {
    int mode;
    string filename;

    cout << "Choose Mode:\n";
    cout << "1. Interactive Mode\n";
    cout << "2. Silent Mode\n";
    cout << "Enter choice: ";
    cin >> mode;

    if (mode != 1 && mode != 2) {
        cout << "Invalid mode!" << endl;
        return 0;
    }

    cout << "Enter input file name: ";
    cin >> filename;

    Organizer system;
    if (!system.loadFile(filename.c_str())) {
        return 0;
    }

    cin.ignore(10000, '\n');

    if (mode == 1) {
        cout << "\nInteractive Mode\n";
    }
    else {
        cout << "\nSilent Mode\n";
        cout << "Simulation Starts...\n";
    }

    system.runSimulator(mode == 1);

    return 0;
}