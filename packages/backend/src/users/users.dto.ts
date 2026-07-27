import { ApiProperty } from '@nestjs/swagger';
import { Transform } from 'class-transformer';
import { IsBoolean, IsEmail, IsEnum, IsOptional, IsString, MaxLength, MinLength } from 'class-validator';
import { Role } from '@prisma/client';

export class CreateUserDto {
  @ApiProperty({ example: 'warehouse1' })
  @IsString()
  @MinLength(2)
  @MaxLength(64)
  @Transform(({ value }: { value: string }) => value.trim().toLowerCase())
  username!: string;

  @ApiProperty({ example: 'Warehouse@123', minLength: 8 })
  @IsString()
  @MinLength(8)
  password!: string;

  @ApiProperty({ example: 'Warehouse Staff' })
  @IsString()
  @MinLength(1)
  fullName!: string;

  @ApiProperty({ required: false, example: 'staff@shop.ir' })
  @IsOptional()
  @IsEmail()
  @Transform(({ value }: { value?: string }) => value?.trim().toLowerCase() || undefined)
  email?: string;

  @ApiProperty({ enum: Role, default: Role.VIEWER })
  @IsEnum(Role)
  @IsOptional()
  role?: Role;
}

export class UpdateUserDto {
  @ApiProperty({ required: false })
  @IsString()
  @MinLength(1)
  @IsOptional()
  fullName?: string;

  @ApiProperty({ required: false, enum: Role })
  @IsEnum(Role)
  @IsOptional()
  role?: Role;

  @ApiProperty({ required: false })
  @IsBoolean()
  @IsOptional()
  isActive?: boolean;
}

export class ChangePasswordDto {
  @ApiProperty({ minLength: 8 })
  @IsString()
  @MinLength(8)
  newPassword!: string;
}
