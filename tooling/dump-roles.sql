-- Der Produktionsdump setzt Besitzer "gartenberg"; die Rolle muss vor dem Einspielen existieren.
CREATE ROLE gartenberg SUPERUSER LOGIN PASSWORD 'postgres';
