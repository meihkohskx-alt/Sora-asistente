player, opponent = 'o', 'x'

# This function returns true if there are moves
# remaining on the board. It returns false if
# there are no moves left to play.
def isMovesLeft(board) :

    for i in range(3) :
        for j in range(3) :
            if (board[i][j] == '_') :
                return True
    return False

# This is the evaluation function as discussed
# in the article ( http://goo.gl/sJgv68 )
def evaluate(b) :

    # Checking for Rows for X or O victory.
    score = 0
    for row in range(3) :
        if (b[row][0] == b[row][1] and b[row][1] == b[row][2]) :
            if (b[row][0] == player) :
                score = 10
            elif (b[row][0] == opponent) :
                score = -10

    # Checking for Columns for X or O victory.
    for col in range(3) :

        if (score == 0 and b[0][col] == b[1][col] and b[1][col] == b[2][col]) :

            if (b[0][col] == player) :
                score = 10
            elif (b[0][col] == opponent) :
                score = -10

    # Checking for Diagonals for X or O victory.
    if (score == 0 and b[0][0] == b[1][1] and b[1][1] == b[2][2]) :

        if (b[0][0] == player) :
            score = 10
        elif (b[0][0] == opponent) :
            score = -10

    if (score == 0 and b[0][2] == b[1][1] and b[1][1] == b[2][0]) :

        if (b[0][2] == player) :
            score = 10
        elif (b[0][2] == opponent) :
            score = -10

    # Else if none of them have won then return 0
    return score

# This is the minimax function. It considers all
# the possible ways the game can go and returns
# the value of the board
def minimax(board, depth, isMax) :
    score = evaluate(board)

    # If Maximizer has won the game return his/her
    # evaluated score
    if (score == 10) :
        return score

    # If Minimizer has won the game return his/her
    # evaluated score
    if (score == -10) :
        return score

    # If there are no more moves and no winner then
    # it is a tie
    if (isMovesLeft(board) == False) :
        return 0

    # If this maximizer's move
    if (isMax) :
        best = -1000

        # Traverse all cells
        for i in range(3) :
            for j in range(3) :

                # Check if cell is empty
                if (board[i][j]=='_') :

                    # Make the move
                    board[i][j] = player

                    # Call minimax recursively and choose
                    # the maximum value
                    best = max( best, minimax(board,
                                            depth + 1,
                                            not isMax) )

                    # Undo the move
                    board[i][j] = '_'
        return best

    # If this minimizer's move
    else :
        best = 1000

        # Traverse all cells
        for i in range(3) :
            for j in range(3) :

                # Check if cell is empty
                if (board[i][j] == '_') :

                    # Make the move
                    board[i][j] = opponent

                    # Call minimax recursively and choose
                    # the minimum value
                    best = min(best, minimax(board, depth + 1, not isMax))

                    # Undo the move
                    board[i][j] = '_'
        return best

# This will return the best possible move for the player
def findBestMove(board) :
    bestVal = -1000
    bestMove = (-1, -1)

    # Traverse all cells, evaluate minimax function for
    # all empty cells. And return the cell with optimal
    # value.
    for i in range(3) :
        for j in range(3) :

            # Check if cell is empty
            if (board[i][j] == '_') :

                # Make the move
                board[i][j] = player

                # compute evaluation function for this
                # move.
                moveVal = minimax(board, 0, False)

                # Undo the move
                board[i][j] = '_'

                # If the value of the current move is
                # more than the best value, then update
                # best/
                if (moveVal > bestVal) :
                    bestMove = (i, j)
                    bestVal = moveVal

    return bestMove


class Gato:
    def __init__(self):
        self.board = [['_']*3 for _ in range(3)]
        self.terminado = False

    def turno(self, casilla):
        if not 1 <= casilla <= 9:
            return "Elige del 1 al 9."
        i, j = divmod(casilla-1,3)
        if self.board[i][j] != '_':
            return "Esa casilla ya está ocupada."
        self.board[i][j] = opponent
        mensaje = ""
        if not evaluate(self.board) and isMovesLeft(self.board):
            i,j = findBestMove(self.board)
            self.board[i][j] = player
            mensaje = f"Elegí la casilla {3*i+j+1}."
        valor = evaluate(self.board)
        if valor or not isMovesLeft(self.board):
            self.terminado = True
            mensaje = {10:"Gané esta ronda.",-10:"¡Ganaste!",0:"Empate."}[valor]
        return mensaje+"\n"+"\n".join(" | ".join(c.upper() if c!='_' else str(i*3+j+1)
                    for j,c in enumerate(fila)) for i,fila in enumerate(self.board))


class Numero:
    def __init__(self, dificil):
        import random
        self.num = random.randint(1, 100)
        self.lives = 6 if dificil else 8
        self.start, self.end = 1,100
        self.terminado = False

    def turno(self, number):
        if number < self.start or number > self.end:
            return f"Elige entre {self.start} y {self.end}."
        self.lives -= 1
        if number == self.num or not self.lives:
            self.terminado = True
            return "¡Acertaste!" if number==self.num else f"Era el {self.num}."
        if self.num < number:
            self.end = number - 1
        else:
            self.start = number + 1
        return f"Está entre {self.start} y {self.end}. Quedan {self.lives} intentos."
