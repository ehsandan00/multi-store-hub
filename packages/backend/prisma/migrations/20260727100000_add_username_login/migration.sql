-- Add username for login; email becomes optional.
ALTER TABLE "User" ADD COLUMN "username" TEXT;

UPDATE "User" SET "username" = LOWER("email");

ALTER TABLE "User" ALTER COLUMN "username" SET NOT NULL;

ALTER TABLE "User" DROP CONSTRAINT "User_email_key";

ALTER TABLE "User" ALTER COLUMN "email" DROP NOT NULL;

CREATE UNIQUE INDEX "User_username_key" ON "User"("username");
