# Feature Specification: Gruppi admin e users di ogni modulo

**Feature Branch**: `004-default-module-groups`

**Created**: 2026-12-23

**Status**: Draft

**Input**: User description: "ci sono due gruppi che sono presenti in tutti i moduli che sono i gruppi admin e users"

**Depends on**: [Gruppi predefiniti dei moduli](../002-predefined-module-groups/spec.md), [Ruoli e permessi](../003-role-permissions/spec.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Trovare admin e users per ogni modulo (Priority: P1)

Per ogni modulo, ogni tenant ha un gruppo `admin` e un gruppo `users`, senza che il modulo li dichiari e senza che qualcuno li crei.

**Why this priority**: è la richiesta: ogni modulo parte con gli stessi due gruppi.

**Independent Test**: registrare un modulo che non dichiara gruppi e verificare che in un tenant nuovo ci siano `admin` e `users`.

**Acceptance Scenarios**:

1. **Given** un modulo senza gruppi dichiarati, **When** si elencano i gruppi di un tenant, **Then** compaiono il suo `admin` e il suo `users`.
2. **Given** due moduli, **When** una persona è aggiunta all'`admin` del primo, **Then** non risulta nell'`admin` del secondo.
3. **Given** il gruppo `admin` o `users` di un modulo, **When** si prova a cancellarlo o rinominarlo, **Then** l'operazione è rifiutata.

4. **Given** una persona nel gruppo `admin` di un modulo, **When** si verifica un permesso di quel modulo, **Then** risulta autorizzata; per un altro modulo no.
5. **Given** una persona attiva che nessuno ha aggiunto a `users`, **When** si elencano i membri, **Then** non compare.
6. **Given** una persona nell'`admin` di `necsora-identity` di un tenant, senza permesso di amministrazione nel token, **When** crea un ruolo in quel tenant, **Then** riesce; in un altro tenant no.

### Edge Cases

- Un modulo dichiara a sua volta `admin` o `users`: non nasce un secondo gruppo; se poi ritira la dichiarazione, il gruppo resta predefinito.
- Un tenant ha un gruppo proprio chiamato `admin` o `users`: resta distinto da quelli dei moduli.
- Modulo rimosso: i due gruppi diventano ordinari, come gli altri predefiniti, con il modulo di origine nel nome.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Per ogni modulo, ciascun tenant MUST avere un gruppo `admin` e un gruppo `users`.
- **FR-002**: I due gruppi MUST seguire le regole dei gruppi predefiniti (non si cancellano, non si rinominano, non scadono) finché il modulo è registrato, qualunque cosa esso dichiari o ritiri.
- **FR-003**: I due gruppi di un modulo MUST essere distinti da quelli di ogni altro modulo.
- **FR-004**: I membri del gruppo `admin` di un modulo MUST avere, nel tenant, tutti i permessi di quel modulo, compresi quelli dichiarati in seguito, senza assegnare ruoli. Per un agente vale il limite dei suoi scope.
- **FR-005**: Fa parte del gruppo `users` solo chi vi viene aggiunto, persona o agente. L'appartenenza da sola non dà permessi: arrivano dai ruoli e profili assegnati al gruppo o ai gruppi da cui eredita.
- **FR-006**: I membri del gruppo `admin` del modulo `necsora-identity` MUST poter leggere e gestire, nel solo proprio tenant, gruppi, relazioni di ereditarietà, ruoli, profili e assegnazioni, compresa l'assegnazione di qualsiasi ruolo a sé stessi. Per un agente vale il limite dei suoi scope.

### Key Entities

- **Gruppo admin**: gruppo predefinito di un modulo in un tenant, pensato per chi lo amministra.
- **Gruppo users**: gruppo predefinito di un modulo in un tenant, pensato per chi lo usa.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Il 100% dei moduli ha `admin` e `users` in ogni tenant senza operazioni di preparazione.
- **SC-002**: Aggiungere un membro a questi gruppi non lo aggiunge a quelli di altri moduli.

## Assumptions

- Ogni modulo ha la propria coppia di gruppi; non è una coppia unica condivisa.
- Un modulo è noto al sistema quando si registra, anche se non dichiara gruppi.
- `users` è il nome esatto richiesto, al plurale.
