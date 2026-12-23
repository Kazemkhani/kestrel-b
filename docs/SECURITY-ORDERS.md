# Order requests: abuse limits and the risk we accept

Silah's order form has no payment and no SMS check, so anyone can send a request. The limits below stop one sender filling a seller's list, without locking out real buyers:

- A request needs Silah's signed visitor cookie and a view of her shop at least 30 seconds earlier.
- At most 3 waiting requests per visitor per seller; per-visitor and per-sticker rate limits; quota is spent only on a stored request.
- Visitors first seen within the hour: at most 20 waiting requests per hour, and 25 in all, per seller and network origin (a hall's shared Wi-Fi is one origin) (IPv4 exact address, IPv6 /64, mapped addresses normalised), stored only as a keyed hash.
- A hard cap on waiting requests per seller, so her call stays short.

The order code is also the buyer's way back to her order page, so nobody else may choose it: the server signs each code for one visitor and one seller, and ignores any other (`docs/CONTRACT.md` section 5).

**Accepted for the prototype:** a determined sender with many networks can still fill a seller's list up to the hard cap. A shared per-seller ceiling for new visitors was tried and removed, because it let one sender lock out every new buyer, and IPv4 is keyed exactly because UAE mobile buyers share carrier addresses. The real fix costs money (confirming the buyer's number by SMS) and waits for Amir's yes. The seller only ever accepts by her own spoken yes, so spam can waste her time but never creates a sale.
