# Feature Specification: Ereditarietà tra gruppi

**Feature Branch**: `006-group-inheritance`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "i gruppi possono avere una relazione di eriditarieta. Se due gruppi sono in questa relazione l'inserimento in un gruppo automaticamente inserisce l'utente anche nell'altro. La relazione pero' non e' biunivoca"

**Depends on**: [Gruppi di utenti e agenti](../001-user-agent-groups/spec.md), [Ruoli e permessi](../003-role-permissions/spec.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Far ereditare un gruppo da un altro (Priority: P1)

Un amministratore stabilisce che il gruppo A eredita da B: chi viene inserito in A fa parte anche di B, ma non il contrario.

**Why this priority**: è il contenuto della richiesta.

**Independent Test**: creare la relazione, inserire una persona in A e una in B, e controllare i membri dei due gruppi.

**Acceptance Scenarios**:

1. **Given** A eredita da B, **When** una persona o un agente viene inserito in A, **Then** risulta membro anche di B.
2. **Given** A eredita da B, **When** qualcuno viene inserito in B, **Then** non risulta membro di A.
3. **Given** un gruppo A con membri, **When** si crea la relazione, **Then** quei membri risultano anche in B.
4. **Given** un membro di B ereditato da A, **When** viene tolto da A o la relazione è eliminata, **Then** esce da B, salvo che vi sia inserito direttamente o per altra via.

---

### User Story 2 - Capire da dove viene un'appartenenza (Priority: P2)

Un amministratore distingue i membri inseriti direttamente da quelli ereditati e vede da quale gruppo arrivano.

**Why this priority**: senza l'origine non si sa dove intervenire per togliere qualcuno.

**Independent Test**: elencare i membri di B con un membro diretto e uno ereditato.

**Acceptance Scenarios**:

1. **Given** un membro ereditato, **When** si elencano i membri, **Then** è indicato il gruppo di origine.
2. **Given** un membro solo ereditato di B, **When** si prova a toglierlo da B, **Then** l'operazione è rifiutata indicando il gruppo di origine.

### Edge Cases

- Catena: se A eredita da B e B da C, chi è in A è anche in C.
- Ciclo (B eredita da A quando A eredita già da B, anche indirettamente): rifiutato.
- Un gruppo eredita da sé stesso: rifiutato.
- Un gruppo eredita da più gruppi, o più gruppi dallo stesso: ammesso.
- Gruppo intermedio scaduto o non ancora valido: l'eredità non passa attraverso di esso.
- Gruppo eliminato: cadono le sue relazioni e le appartenenze che ne derivavano.
- Gruppi di tenant diversi: relazione rifiutata.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Gli amministratori MUST poter creare ed eliminare una relazione di ereditarietà tra due gruppi dello stesso tenant.
- **FR-002**: La relazione MUST avere un verso: se A eredita da B, i membri di A sono membri di B e non viceversa.
- **FR-003**: La relazione MUST valere in modo transitivo e per persone e agenti.
- **FR-004**: Il sistema MUST rifiutare ogni relazione che crei un ciclo.
- **FR-005**: Le appartenenze ereditate MUST seguire sempre lo stato attuale dei gruppi e delle relazioni, senza interventi manuali.
- **FR-006**: Un membro ereditato MUST ricevere gli stessi ruoli, profili e permessi di un membro diretto, compresi quelli del gruppo `admin`.
- **FR-007**: Gli elenchi di membri e di gruppi MUST distinguere appartenenze dirette ed ereditate, con l'origine.
- **FR-008**: Un'appartenenza solo ereditata MUST NOT poter essere rimossa dal gruppo ereditato.
- **FR-009**: L'ereditarietà MUST valere solo attraverso gruppi validi alla data della verifica.
- **FR-010**: La creazione e l'eliminazione di una relazione, e le appartenenze che cambiano di conseguenza, MUST essere notificate agli altri componenti.
- **FR-011**: Un membro MUST comparire una sola volta in un gruppo, con tutte le sue origini. Aggiungere direttamente chi è già membro per eredità MUST registrare l'appartenenza diretta, che resta se l'eredità viene meno.
- **FR-012**: Togliere l'appartenenza diretta di un membro che è anche ereditato MUST lasciarlo membro per eredità.

### Key Entities

- **Relazione di ereditarietà**: legame con un verso tra il gruppo che eredita e il gruppo ereditato, dello stesso tenant.
- **Appartenenza ereditata**: appartenenza che deriva da una relazione, con il suo gruppo di origine.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Un solo inserimento basta perché un membro risulti in tutti i gruppi ereditati.
- **SC-002**: Dopo una rimozione, il 100% delle appartenenze che ne derivavano non risulta più dalla verifica successiva.
- **SC-003**: Per ogni appartenenza è possibile indicare se è diretta o da quale gruppo deriva.

## Assumptions

- Anche i gruppi predefiniti possono ereditare ed essere ereditati.
- Le relazioni le stabiliscono gli amministratori del tenant; nessuna è creata automaticamente.
- Le relazioni non hanno date di validità proprie.
- La scadenza di un gruppo non genera notifiche, nemmeno per le appartenenze ereditate.
