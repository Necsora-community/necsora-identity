# Feature Specification: Gruppi predefiniti dei moduli

**Feature Branch**: `002-predefined-module-groups`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "ogni modulo puo' avere dei gruppi predefiniti che esistono sempre e non possono essere cancellati"

**Depends on**: [Gruppi di utenti e agenti](../001-user-agent-groups/spec.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Trovare i gruppi predefiniti già pronti (Priority: P1)

Un modulo dichiara i propri gruppi predefiniti. In ogni tenant questi gruppi esistono senza che nessuno li crei, e l'amministratore vi aggiunge persone e agenti.

**Why this priority**: permette al modulo di contare sui suoi gruppi fin dal primo utilizzo.

**Independent Test**: dichiarare un gruppo per un modulo, aprire un tenant mai usato, trovare il gruppo e aggiungervi un membro.

**Acceptance Scenarios**:

1. **Given** un modulo che dichiara un gruppo, **When** si elencano i gruppi di un tenant qualsiasi, anche nuovo, **Then** il gruppo compare, indicato come predefinito e con il modulo di appartenenza.
2. **Given** un gruppo predefinito, **When** un amministratore aggiunge o toglie un membro, **Then** la modifica vale solo in quel tenant.

---

### User Story 2 - I gruppi predefiniti sono protetti (Priority: P2)

Nessuno può cancellare o rinominare un gruppo predefinito.

**Why this priority**: è la garanzia richiesta: il gruppo esiste sempre.

**Independent Test**: provare a cancellare e a rinominare un gruppo predefinito.

**Acceptance Scenarios**:

1. **Given** un gruppo predefinito, **When** un amministratore prova a cancellarlo, **Then** l'operazione è rifiutata con il motivo e il gruppo resta com'era.
2. **Given** un gruppo predefinito, **When** un amministratore prova a rinominarlo, **Then** l'operazione è rifiutata.

### Edge Cases

- Due moduli dichiarano lo stesso nome: sono due gruppi distinti.
- Un tenant ha già un gruppo proprio con lo stesso nome: restano distinti e il gruppo del tenant non cambia.
- Il gruppo predefinito resta senza membri: continua a esistere.
- Un modulo ritira la dichiarazione o viene rimosso: il gruppo diventa ordinario, conserva i membri, prende nel nome il modulo di origine e può essere cancellato.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Un modulo MUST poter dichiarare zero o più gruppi predefiniti.
- **FR-002**: Per ogni dichiarazione, ciascun tenant, compresi quelli nuovi, MUST avere un proprio gruppo predefinito, senza azioni dell'amministratore.
- **FR-003**: Un gruppo predefinito MUST NOT poter essere cancellato o rinominato finché il modulo lo dichiara.
- **FR-004**: Gli amministratori MUST poter gestire i membri dei gruppi predefiniti come quelli degli altri gruppi.
- **FR-005**: Ogni gruppo predefinito MUST essere identificato dalla coppia modulo e nome, e riconoscibile come predefinito.
- **FR-006**: Gli amministratori dei tenant MUST NOT poter creare o modificare le dichiarazioni dei moduli.
- **FR-007**: Quando un modulo ritira una dichiarazione (esclusi `admin` e `users` di un modulo ancora registrato, vedi [004](../004-default-module-groups/spec.md)), il gruppo MUST diventare ordinario senza perdere i membri; il suo nome MUST includere il modulo di origine e restare unico tra i gruppi del tenant; da allora le sue date si possono modificare.
- **FR-008**: Dichiarare più volte lo stesso gruppo MUST NOT duplicarlo né alterarne i membri.
- **FR-009**: Un gruppo predefinito MUST essere sempre valido: non ha data di fine e le sue date non si possono modificare.

### Key Entities

- **Modulo**: parte di un'applicazione che usa i gruppi.
- **Dichiarazione**: modulo e nome di un gruppo predefinito.
- **Gruppo predefinito**: gruppo di un solo tenant, nato da una dichiarazione; tenant diversi hanno gruppi distinti, ciascuno con i propri membri. La dichiarazione non è un gruppo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In un tenant nuovo il 100% dei gruppi predefiniti è disponibile senza alcuna operazione di preparazione.
- **SC-002**: Il 100% dei tentativi di cancellare o rinominare un gruppo predefinito è rifiutato.
- **SC-003**: Nessun membro va perso quando un modulo ripete o ritira una dichiarazione.

## Assumptions

- "Modulo" indica un componente dell'applicazione (per esempio un componente Necsora).
- Le dichiarazioni sono gestite da chi installa i moduli, non dai tenant.
- I gruppi predefiniti nascono senza membri; l'inserimento automatico è fuori ambito.
- Disattivazione e revoca tolgono i membri anche dai gruppi predefiniti.
- Questa funzione aggiunge un'eccezione alla possibilità di rinominare ed eliminare i gruppi prevista in 001.
