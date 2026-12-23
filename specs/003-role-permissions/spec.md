# Feature Specification: Ruoli e permessi

**Feature Branch**: `003-role-permissions`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "un ruolo consente ad un utente ad un agente o ad un gruppo di poter eseguire una funzione o vedere un dato"

**Depends on**: [Gruppi di utenti e agenti](../001-user-agent-groups/spec.md), [Gruppi predefiniti dei moduli](../002-predefined-module-groups/spec.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Assegnare un ruolo (Priority: P1)

Un amministratore definisce un ruolo con le funzioni che permette di eseguire e i dati che permette di vedere, e lo assegna a una persona, a un agente o a un gruppo.

**Why this priority**: è il modo in cui si concede un permesso.

**Independent Test**: creare un ruolo con una funzione, assegnarlo a una persona e verificare che risulti autorizzata, e che una persona senza ruolo non lo sia.

**Acceptance Scenarios**:

1. **Given** un ruolo con una funzione, **When** viene assegnato a una persona o a un agente, **Then** risulta che può eseguirla.
2. **Given** un ruolo assegnato a un gruppo valido, **When** si verifica un membro, **Then** risulta autorizzato.
3. **Given** un'assegnazione, **When** viene tolta, **Then** il permesso non risulta più, salvo che arrivi da un altro ruolo.

---

### User Story 2 - Verificare un permesso (Priority: P2)

Un modulo chiede se un certo soggetto può eseguire una funzione o vedere un dato, e applica la risposta.

**Why this priority**: senza verifica i ruoli non hanno effetto.

**Independent Test**: chiedere lo stesso permesso per un soggetto autorizzato e per uno non autorizzato.

**Acceptance Scenarios**:

1. **Given** un soggetto senza alcun ruolo che lo conceda e fuori dal gruppo `admin` del modulo, **When** si chiede il permesso, **Then** la risposta è no.
2. **Given** un soggetto autorizzato solo tramite un gruppo scaduto, **When** si chiede il permesso, **Then** la risposta è no.

---

### User Story 3 - Capire perché un soggetto ha un permesso (Priority: P3)

Un amministratore vede i permessi di un soggetto e da quale ruolo o gruppo arrivano.

**Why this priority**: serve per controllare e correggere le assegnazioni.

**Independent Test**: dare lo stesso permesso direttamente e tramite gruppo e verificare che compaiano entrambe le origini.

**Acceptance Scenarios**:

1. **Given** un permesso ricevuto da un gruppo, **When** l'amministratore guarda i permessi del soggetto, **Then** vede ruolo e gruppo di origine.

### Edge Cases

- Gruppo senza membri: il ruolo si può assegnare e vale per chi entrerà.
- Persona disattivata o agente revocato: nessun permesso.
- Ruolo eliminato: cadono le sue assegnazioni.
- Gruppo eliminato: cadono le assegnazioni di ruoli al gruppo; i ruoli restano.
- Funzione o dato non più dichiarato dal modulo: non è più concesso.
- Ruolo, soggetto o gruppo di un altro tenant: trattato come inesistente.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Un ruolo MUST appartenere a un solo tenant e avere un identificativo univoco e un nome unico nel tenant.
- **FR-002**: Un ruolo MUST raccogliere zero o più permessi: eseguire una funzione o vedere un dato.
- **FR-003**: Il permesso di vedere un dato MUST riferirsi a un tipo di dato (es. le fatture) e valere per tutti i suoi elementi e campi nel tenant.
- **FR-004**: I moduli MUST poter dichiarare le funzioni e i dati su cui si concedono permessi.
- **FR-005**: Gli amministratori MUST poter creare, modificare ed eliminare ruoli, e assegnarli o toglierli a persone, agenti e gruppi.
- **FR-006**: I permessi di un soggetto MUST essere l'unione di quelli dei ruoli ricevuti direttamente e tramite i gruppi validi di cui è membro, anche attraverso i [profili](../005-role-profiles/spec.md).
- **FR-007**: In assenza di un ruolo che lo concede, un permesso MUST essere negato, salvo per i membri del gruppo `admin` del modulo ([004](../004-default-module-groups/spec.md)).
- **FR-008**: Per un agente, un ruolo MUST NOT concedere più di quanto consentono i suoi scope.
- **FR-009**: Il sistema MUST permettere di verificare un singolo permesso e di elencare i permessi di un soggetto con la loro origine.
- **FR-010**: Una revoca o una modifica MUST valere dalla verifica successiva.
- **FR-011**: Le modifiche a ruoli e assegnazioni MUST essere notificate agli altri componenti.
- **FR-012**: I ruoli attuali (`owner`, `admin`, `member`, `viewer`) MUST essere eliminati: le persone non hanno più un ruolo fisso, e cade l'obbligo di avere un `owner` attivo.
- **FR-013**: Nel passaggio, i ruoli attuali MUST NOT essere convertiti in ruoli del nuovo modello.

### Key Entities

- **Ruolo**: insieme di permessi con identificativo e nome, di un tenant.
- **Permesso**: eseguire una funzione o vedere un dato dichiarati da un modulo.
- **Assegnazione**: legame tra un ruolo e una persona, un agente o un gruppo dello stesso tenant.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Un amministratore dà un permesso a tutti i membri di un gruppo con una sola assegnazione.
- **SC-002**: Il 100% delle verifiche senza un ruolo che conceda il permesso risponde no, salvo per i membri del gruppo `admin` del modulo.
- **SC-003**: Per ogni permesso di un soggetto è possibile indicare da dove arriva.
- **SC-004**: Una revoca ha effetto dalla verifica successiva nel 100% dei casi.

## Assumptions

- I ruoli li creano gli amministratori del tenant; ruoli predefiniti dai moduli sono fuori ambito.
- I ruoli solo concedono: non esistono divieti espliciti.
- Ruoli dentro altri ruoli sono fuori ambito.
- Questo componente risponde alle verifiche; applicare la risposta spetta a chi espone la funzione o il dato.
- Ruoli e assegnazioni non hanno date di validità proprie.
- Gli amministratori di un tenant sono chi ha il permesso di amministrazione del componente nel token e i membri del gruppo `admin` del modulo `necsora-identity` di quel tenant.
- L'eliminazione è un cambiamento non compatibile per chi usa il ruolo delle persone.
- Singoli campi ed elementi sono fuori ambito.
