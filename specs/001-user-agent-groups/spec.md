# Feature Specification: Gruppi di utenti e agenti

**Feature Branch**: `001-user-agent-groups`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "un gruppo e' un insieme di utenti o agenti"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Creare un gruppo e gestirne i membri (Priority: P1)

Un amministratore crea un gruppo nel tenant, vi aggiunge persone e agenti, li toglie e ne vede i membri.

**Why this priority**: è il nucleo della funzione e da solo è già utilizzabile.

**Independent Test**: creare un gruppo, aggiungere una persona e un agente, elencare i membri, toglierne uno.

**Acceptance Scenarios**:

1. **Given** un tenant, **When** l'amministratore crea un gruppo con un nome non ancora usato, **Then** il gruppo esiste e non ha membri.
2. **Given** un gruppo, **When** vi aggiunge una persona attiva e un agente attivo, **Then** entrambi compaiono tra i membri, distinguibili per tipo.
3. **Given** un membro, **When** viene tolto, **Then** non compare più nel gruppo e resta nel tenant.
4. **Given** un membro già presente, **When** viene aggiunto di nuovo, **Then** l'elenco non cambia e non c'è errore.

---

### User Story 2 - Conoscere i gruppi di una persona o di un agente (Priority: P2)

Un'applicazione chiede di quali gruppi fa parte una persona o un agente.

**Why this priority**: permette alle applicazioni di usare i gruppi nelle proprie decisioni.

**Independent Test**: mettere un membro in due gruppi e verificare che la risposta li riporti entrambi.

**Acceptance Scenarios**:

1. **Given** una persona in due gruppi, **When** se ne chiedono i gruppi, **Then** li riceve entrambi.
2. **Given** un agente in nessun gruppo, **When** se ne chiedono i gruppi, **Then** riceve un elenco vuoto.

---

### User Story 3 - Rinominare ed eliminare un gruppo (Priority: P3)

Un amministratore corregge il nome di un gruppo o elimina un gruppo che non serve più.

**Why this priority**: manutenzione, utile dopo che i gruppi sono in uso.

**Independent Test**: rinominare un gruppo, poi eliminarlo e controllare che i suoi membri esistano ancora.

**Acceptance Scenarios**:

1. **Given** un gruppo con membri, **When** viene rinominato, **Then** i membri non cambiano.
2. **Given** un gruppo con membri, **When** viene eliminato, **Then** non compare più e persone e agenti restano invariati.

### Edge Cases

- Nome già usato da un altro gruppo creato dal tenant: rifiutato. In un altro tenant, o uguale a quello di un gruppo predefinito: ammesso.
- Aggiunta di una persona disattivata o di un agente revocato: rifiutata.
- Membro o gruppo di un altro tenant: trattato come inesistente.
- Gruppo non ancora valido o scaduto: si possono gestire i membri, ma non conta per loro.
- Gruppo con inizio e fine nello stesso giorno: è valido per quel giorno.
- Disattivazione di una persona: lei e gli agenti che possiede escono da tutti i gruppi.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Un gruppo MUST essere un insieme di membri di un tenant; ogni membro è una persona o un agente, e uno stesso gruppo può contenere entrambi.
- **FR-002**: Gli amministratori MUST poter creare, rinominare ed eliminare gruppi.
- **FR-003**: Il nome di un gruppo creato dal tenant MUST essere unico tra i gruppi creati dal tenant; il nome di un gruppo predefinito MUST essere unico per modulo (modulo e nome).
- **FR-004**: Gli amministratori MUST poter aggiungere e togliere membri.
- **FR-005**: Una persona o un agente MUST poter appartenere a più gruppi, o a nessuno, e comparire una sola volta tra i membri di ciascuno, anche se l'appartenenza ha più origini ([006](../006-group-inheritance/spec.md)).
- **FR-006**: Chi ha accesso in lettura MUST poter elencare i gruppi, i membri di un gruppo e i gruppi di un membro.
- **FR-007**: La disattivazione di una persona e la revoca di un agente MUST toglierli da tutti i gruppi.
- **FR-008**: Un gruppo da solo MUST NOT assegnare permessi: i suoi membri li ricevono solo dai ruoli e profili assegnati al gruppo o ai gruppi da cui eredita, con l'eccezione del gruppo `admin` dei moduli ([004](../004-default-module-groups/spec.md)). L'appartenenza non amplia gli scope di un agente.
- **FR-009**: Creazione, modifica (nome e date di validità) ed eliminazione di un gruppo, e aggiunta e rimozione di un membro, MUST essere notificate agli altri componenti.
- **FR-010**: I gruppi MUST essere isolati per cliente e tenant.
- **FR-011**: Ogni gruppo MUST appartenere a un solo tenant; non esistono gruppi globali o condivisi.
- **FR-012**: Ogni gruppo MUST avere un identificativo univoco, assegnato dal sistema, che non cambia e non viene riusato.
- **FR-013**: Ogni gruppo MUST avere un nome e una data di inizio validità; se non indicata, è il giorno di creazione.
- **FR-014**: La data di fine validità è facoltativa; senza di essa il gruppo non scade. Una fine precedente all'inizio MUST essere rifiutata.
- **FR-015**: Gli amministratori MUST poter modificare le date di validità.
- **FR-016**: Fuori dal periodo di validità il gruppo MUST conservare i membri e restare visibile nell'elenco dei gruppi, ma MUST NOT comparire tra i gruppi di un membro.

### Key Entities

- **Gruppo**: insieme di membri con identificativo univoco, nome, data di inizio validità e data di fine validità (facoltativa); appartiene a un solo tenant.
- **Membro**: una persona o un agente dello stesso tenant.
- **Appartenenza**: legame tra un membro e un gruppo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Un amministratore crea un gruppo e vi aggiunge un primo membro con due operazioni.
- **SC-002**: Membri di un gruppo e gruppi di un membro si ottengono ciascuno con una sola richiesta (salvo paginazione).
- **SC-003**: Nessuna persona disattivata o agente revocato compare in un gruppo.
- **SC-004**: L'introduzione dei gruppi, da sola, non richiede modifiche alle applicazioni che oggi usano il componente; l'eliminazione dei ruoli attuali, prevista in [003](../003-role-permissions/spec.md), le richiede.

## Assumptions

- "Utenti o agenti" significa che un gruppo può contenerli insieme.
- I permessi tramite ruoli sono definiti in [Ruoli e permessi](../003-role-permissions/spec.md).
- Un gruppo non ha altri gruppi come membri; il legame tra gruppi è l'[ereditarietà](../006-group-inheritance/spec.md).
- Le date sono giorni di calendario (UTC), con inizio e fine compresi.
- La scadenza di un gruppo non genera notifiche.
- Un nome resta occupato anche se il gruppo è scaduto.
- Possono amministrare i gruppi gli stessi amministratori definiti in [003](../003-role-permissions/spec.md); per la lettura valgono i permessi attuali, oltre all'appartenenza all'`admin` di `necsora-identity` ([004](../004-default-module-groups/spec.md)).
