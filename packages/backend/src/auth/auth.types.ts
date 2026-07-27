import type { Role } from '@prisma/client';

export interface JwtPayload {
  sub: string; // user id
  username: string;
  role: Role;
  type: 'access' | 'refresh';
  iat?: number;
  exp?: number;
}

export interface AuthenticatedUser {
  id: string;
  username: string;
  role: Role;
}
