# Feature Specification: Profili

**Feature Branch**: `005-role-profiles`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "un profilo e' un insieme di ruoli"

**Depends on**: [Ruoli e permessi](../003-role-permissions/spec.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Assegnare più ruoli in un colpo solo (Priority: P1)

Un amministratore crea un profilo, vi mette alcuni ruoli e lo assegna a una persona, a un agente o a un gruppo.

**Why this priority**: è lo scopo del profilo: non ripetere le stesse assegnazioni.

**Independent Test**: creare un profilo con due ruoli, assegnarlo e verificare i permessi di entrambi.

**Acceptance Scenarios**:

1. **Given** un profilo con due ruoli, **When** viene assegnato a una persona o a un agente, **Then** risultano i permessi di entrambi.
2. **Given** un profilo assegnato a un gruppo valido, **When** si verifica un membro, **Then** risultano i permessi del profilo.
3. **Given** un profilo scaduto o non ancora valido, **When** si verifica un assegnatario, **Then** il profilo non concede nulla.

---

### User Story 2 - Modificare un profilo (Priority: P2)

Un amministratore aggiunge o toglie ruoli e il cambiamento vale per tutti quelli a cui il profilo è assegnato.

**Why this priority**: evita di correggere le assegnazioni una per una.

**Independent Test**: togliere un ruolo da un profilo assegnato e ripetere la verifica.

**Acceptance Scenarios**:

1. **Given** un profilo assegnato, **When** vi si aggiunge un ruolo, **Then** il permesso risulta dalla verifica successiva.
2. **Given** un ruolo ricevuto anche direttamente, **When** lo si toglie dal profilo, **Then** il permesso resta.

### Edge Cases

- Profilo senza ruoli: ammesso, non concede nulla.
- Profilo eliminato: cadono le sue assegnazioni, i ruoli restano.
- Ruolo eliminato: esce da tutti i profili.
- Gruppo eliminato: cadono le assegnazioni di profili al gruppo; i profili restano.
- Stesso ruolo in più profili di un soggetto: vale una volta.
- Ruolo ricevuto anche direttamente o da un altro profilo valido: resta quando il profilo scade.
- Profilo con inizio e fine nello stesso giorno: è valido per quel giorno.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Un profilo MUST essere un insieme di zero o più ruoli dello stesso tenant.
- **FR-002**: Un profilo MUST appartenere a un solo tenant e avere un identificativo univoco e un nome unico nel tenant.
- **FR-003**: Gli amministratori MUST poter creare, modificare ed eliminare profili e gestirne i ruoli.
- **FR-004**: Gli amministratori MUST poter assegnare e togliere un profilo a persone, agenti e gruppi.
- **FR-005**: Chi riceve un profilo MUST avere i permessi di tutti i suoi ruoli, secondo il contenuto del profilo al momento della verifica.
- **FR-006**: Un ruolo MUST poter stare in più profili ed essere assegnato anche da solo.
- **FR-007**: Per un agente, un profilo MUST NOT concedere più di quanto consentono i suoi scope.
- **FR-008**: Nel mostrare l'origine di un permesso, il sistema MUST indicare anche il profilo.
- **FR-009**: Le modifiche a profili e assegnazioni MUST essere notificate agli altri componenti.
- **FR-010**: Ogni profilo MUST avere una data di inizio validità; se non indicata, è il giorno di creazione.
- **FR-011**: La data di fine validità è facoltativa; una fine precedente all'inizio MUST essere rifiutata.
- **FR-012**: Gli amministratori MUST poter modificare le date di validità.
- **FR-013**: Fuori dal periodo di validità un profilo MUST NOT concedere permessi, ma MUST conservare ruoli e assegnazioni e restare visibile.

### Key Entities

- **Profilo**: insieme di ruoli con identificativo, nome, data di inizio e data di fine validità (facoltativa), di un tenant.
- **Assegnazione di profilo**: legame tra un profilo e una persona, un agente o un gruppo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Un amministratore dà a un soggetto tutti i ruoli di un profilo con una sola assegnazione.
- **SC-002**: Una modifica a un profilo vale per il 100% degli assegnatari dalla verifica successiva.

## Assumptions

- Un profilo si assegna agli stessi soggetti di un ruolo, e un soggetto può averne più di uno.
- Un profilo contiene solo ruoli: non permessi diretti né altri profili.
- Le date sono giorni di calendario (UTC), con inizio e fine compresi.
- La scadenza di un profilo non genera notifiche.
- Profili predefiniti dai moduli sono fuori ambito.
