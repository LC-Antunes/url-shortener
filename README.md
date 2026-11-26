# Decision log ill keep on updating every few commits:
## Pre-Milestone
- I decided to use flask instead of FastAPI just because I wanted to use a simpler framework, I might go and change it to FastAPI if I have trouble implementing my own input validation.
## Milestone 1
- I decided for the case of link collision, if two links produce the same N characters of SHA-256 encoding, I'll add a count to the url and hash again. Possibly meaning ill prepend/append a counter to the link that collides, as I researched this changes the entire output, rather than what I previously thought just changes/adds 1 character to the output.
- Q: Should the redirect send users straight into the url they typed? A: I don't think so as long as the redirect sends them back specifically to the page they want. Plus the url normalization wont touch too many things before the path, so queries and the path will still remain a specific link within the database.
- Non-ASCII domains are not converted into ASCII yet just because i expect most of my clients to use links that dont have special characters. The same domain may get two codes, but ill revisit this later.
- Chose short link length N = 7 because the retry chance stays under 1% up to ~40 billion links.
- Reject URL's with no scheme as defaulting to one can give users the wrong short link. Afterwards I might implement a system that asks the user for http or https if they provide no scheme.
- I decided to use the redirect return code 302 instead of 301. This is because I dont want users to cache a code in their browser that might change or lead to a website that can turn malicious. The Cons that come with this is: clients might have to wait to be redirected, traffic could pile up if I dont handle load balancing correctly, and every click costs a round trip to the server.
- Status codes: 400 for bad input, 500 for internal server errors
## Milestone 2
- for the SQL the primary key should be the code since we mainly always lookup for codes (even when doing code by url, we just would recompute it and check the database)
- putting a unique constraint on the URL's too would help with future link deletions where both the link added into the deleted spot and the link in the collided counter spot are the same (it wouldnt let this happen). Con is that it takes up disk space and makes insertions a little bit slower but pros are that usually redirects are more common than inserts and url lookup would be faster.
- One connection in Flask passed down through g into the shortener.py's functions. Why? so that the app already sets up for multiple connections to the database.
## Milestone 3